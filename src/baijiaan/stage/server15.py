"""RC16 local-only single-screen integration. No production credentials or external callbacks."""
import argparse,asyncio,logging,os,re,sys,tempfile,threading,webbrowser
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[3]/"frontend"/"stage"
BASE='http://127.0.0.1:5215'
for key in list(os.environ):
    if key.startswith(('BAIJIAAN_', 'LLM_', 'FEISHU_', 'HA_', 'DASHSCOPE_', 'OPENAI_')):
        del os.environ[key]
os.environ.update(PYTHON_DOTENV_DISABLED='1',BAIJIAAN_MODE='sim',BAIJIAAN_RATE_LIMIT_PER_MIN='500',
                  LLM_API_BASE='http://127.0.0.1:1')

from fastapi import FastAPI,HTTPException,Request
from fastapi.responses import FileResponse,JSONResponse,Response
from baijiaan.stage.controller15 import Controller,Conflict
from baijiaan.stage.house15 import House15
from baijiaan.stage.local_app import transcribe
import uvicorn

from baijiaan.stage.web import Step

def make(c3,s3,standby=False,quick=False):
    from baijiaan.api.app import app as backend
    from baijiaan.config import get_settings
    cfg=get_settings()
    if cfg.has_real_llm_key or cfg.feishu_webhook_url or cfg.mode!='sim':raise RuntimeError('需要静默演示模式')
    ctl=Controller(House15(backend),c3,s3,standby,quick)
    @asynccontextmanager
    async def life(app):
        async with backend.router.lifespan_context(backend):
            await ctl.start()
            try:yield
            finally:await ctl.close()
    app=FastAPI(lifespan=life,docs_url=None,openapi_url=None,redoc_url=None)
    @app.middleware('http')
    async def guard(req,call_next):
        if req.headers.get('host')!=BASE[7:] or req.headers.get('origin',BASE)!=BASE or (
                req.method=='POST' and (req.headers.get('origin')!=BASE or not req.headers.get('content-length','').isdigit()
                    or int(req.headers['content-length'])>(460800 if req.url.path=='/hear' else 8192))):
            return Response(status_code=403)
        resp=await call_next(req)
        resp.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
            'X-Frame-Options':'SAMEORIGIN','Permissions-Policy':'microphone=(self), camera=()',
            'Cross-Origin-Resource-Policy':'same-origin'})
        return resp

    @app.get('/link/state')
    async def get_state(run:str='',seq:int=-1):
        if run==ctl.run and seq==ctl.seq:
            try:await asyncio.wait_for(ctl.changed.wait(),16)
            except asyncio.TimeoutError:pass
        return ctl.view()

    @app.post('/link/step')
    async def step(body:Step):
        if body.run!=ctl.run:return JSONResponse({'message':'服务已重启，请刷新页面'},409)
        try:
            await ctl.action(body.id,body.who,body.person,body.reply,body.rev)
            return ctl.view()
        except Conflict as e:return JSONResponse({'message':str(e)},409)
        except Exception as exc:
            print('未确认',type(exc).__name__,getattr(getattr(exc,'response',None),'status_code',''),flush=True)
            return JSONResponse({'message':'后端未确认，请核对当前进度后再试'},409)

    hear_lock=asyncio.Lock()
    @app.post('/{kind}')
    async def voice(kind:str,req:Request):
        raw=await req.body()
        if req.headers.get('content-type')!='application/octet-stream':raise HTTPException(415)
        if kind=='hear' and (not raw or len(raw)>=3200 and len(raw)%2==0):
            async with hear_lock:
                try:return dict(text=await asyncio.to_thread(transcribe,raw))
                except Exception:raise HTTPException(503,"未安装离线识别资源") from None
        try:
            if kind=='say' and 0<len(raw)<=560:
                from baijiaan.stage.speak13 import synthesize
                return Response(await asyncio.to_thread(synthesize,raw.decode('utf8')),media_type='audio/wav')
            if kind=='chat' and raw:
                from baijiaan.stage.chat12 import complete
                return dict(text=await asyncio.to_thread(complete,raw))
        except Exception:raise HTTPException(503) from None
        raise HTTPException(400)

    @app.get('/{path:path}')
    async def files(path:str):
        path=path or 'stage.html'
        if not re.fullmatch(r'(?:assets/)?[a-zA-Z0-9_-]+\.(?:html|css|js|svg|png|ogg)',path):
            raise HTTPException(404)
        file=(ROOT/path).resolve()
        if not file.is_relative_to(ROOT) or not file.is_file():raise HTTPException(404)
        return FileResponse(file)
    return app

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--open',action='store_true')
    parser.add_argument('--standby',action='store_true',help='提前加载音箱临时程序，等待问安指令')
    parser.add_argument('--quick',action='store_true',help='一次性实机演练，有人且持续少动至少 30 秒')
    for name in ['c3','s3']:parser.add_argument('--'+name,default='',type=str.upper)
    opt=parser.parse_args()
    if (opt.c3 and opt.c3==opt.s3) or any(x and not re.fullmatch('COM[1-9][0-9]{0,3}',x) for x in [opt.c3,opt.s3]):
        parser.error('请指定两个不同的有效端口')
    try:
        with urlopen(BASE+'/link/state',timeout=.8) as r:existed=r.status==200 and b'signals' in r.read()
    except Exception:existed=False
    if existed:
        if opt.c3 or opt.s3:raise SystemExit('请先关闭原联调窗口，再指定硬件端口')
        if opt.open:webbrowser.open(BASE+'/stage.html')
        sys.exit()
    with tempfile.TemporaryDirectory(prefix='bja-stage-') as tmp:
        os.chdir(tmp)
        logging.disable(logging.INFO)
        os.environ['BAIJIAAN_DB_PATH']=str(Path(tmp)/'local.sqlite3')
        try:
            app=make(opt.c3,opt.s3,opt.standby,opt.quick)
            if opt.open:threading.Timer(1.25,webbrowser.open,args=[BASE+'/stage.html']).start()
            print('百家安 RC16  '+BASE+'/stage.html',flush=True)
            uvicorn.run(app,host='127.0.0.1',port=5215,log_config=None,access_log=False,log_level='warning',timeout_graceful_shutdown=3)
        finally:
            logging.shutdown()
            os.chdir(ROOT)
