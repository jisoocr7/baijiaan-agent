static const char page[] = R"PAGE(<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>百家安 · 家人</title>
<style>
*{box-sizing:border-box}body{background:#f5f5fb;color:#252646;margin:0;font-family:system-ui,sans-serif}main{margin:auto;padding:24px 19px;max-width:495px}header,section,aside{display:flex;align-items:center;justify-content:space-between}header{font-size:20px;font-weight:700;gap:9px}header svg{width:32px}small{font-size:14px;font-weight:500;color:#62627b;margin-left:auto}i{width:9px;height:9px;background:#9495a6;display:inline-block;border-radius:50%;margin-right:6px}article,footer{border-radius:28px;padding:25px 22px;margin-top:24px;background:white}article{position:relative;overflow:hidden;min-height:273px;background:linear-gradient(155deg,#e4e3ff,#f4ecfa 55%,#ffdfc7);padding-bottom:88px}article svg{width:100%;position:absolute;left:0;bottom:-1px}h1{font-size:clamp(26px,7vw,33px);line-height:1.22;letter-spacing:-1px;margin:13px 0}p{margin:0;color:#555574;line-height:1.65}aside{margin-top:23px;font-size:15px}footer{margin-top:16px;padding:20px}section{font-size:16px;padding:13px 0;border-top:1px solid #eeeef6}section:first-child{border:0;padding-top:0}section:last-child{padding-bottom:0}time{color:#63647d}button{display:block;background:#5746bf;border:none;color:white;border-radius:18px;padding:16px;font-size:18px;font-weight:700;margin-top:18px;width:100%}button:disabled{background:#686785}button[hidden]{display:none}#note{margin:18px 5px;font-size:14px}body[data-s="4"] article{background:linear-gradient(155deg,#ffe0dc,#fff0e0)}body[data-s="4"] h1{color:#a02035}body[data-s="4"] button{background:#ae203d}body[data-s="3"] article{background:linear-gradient(145deg,#d6f2e9,#fff4e2)}body[data-s="3"] h1{color:#176549}
</style><main><header><svg viewBox="0 0 48 48"><path d="M4 20Q2 16 8 12L19 4Q24 0 29 4L41 13Q46 17 44 21V36Q44 45 34 45H14Q4 45 4 36Z" fill="#5648bd"/><path d="M24 36C20 33 11 28 14 21Q18 15 24 21Q30 15 34 21C37 28 28 33 24 36" fill="#fff1dd"/></svg>百家安<small><i id=dot></i><span id=link>连接中</span></small></header>
<article aria-live=polite><b>妈妈的近况</b><h1 id=title>正在连接小安</h1><p id=detail>请保持手机连接小安的无线网络。</p>
<svg viewBox="0 0 360 90"><circle cx="288" cy="42" r="31" fill="#fff7da"/><path d="M0 28Q89 30 168 48T360 33V90H0" fill="#c4bce8"/><path d="M0 68Q150 30 360 70V90H0" fill="#a99fdc"/><path fill="#fff3d5" d="M242 51h38v25h-38z"/><path fill="#6e60ae" d="M234 53l27-17 27 17zM250 60h7v7h-7zm14 0h9v16h-9z"/><path d="M0 89Q60 53 176 74T360 58V90H0" fill="#8176c3"/></svg></article>
<button id=ack hidden>我已看到</button>
<aside><b>这次问安</b><small id=ago></small></aside><footer><section>发起方式<time id=source>等待连接</time></section><section>处理进度<time id=phase>等待连接</time></section><section>家人确认<time id=seen>—</time></section></footer><p id=note>确认已读不会拨打电话。仅在小安附近直连查看。请保持页面打开，离开此网络后不会收到提醒。</p></main>
<script>
const $=id=>document.getElementById(id);
const labels=[['小安在守护','有问安结果时，会显示在这里。','等待问安'],['小安正在问候','等妈妈说完，我们再看结果。','正在问候'],['正在听妈妈回答','声音只在小安上处理。','等待回答'],['妈妈已报平安','小安听到了报平安的回答。','收到报平安'],['妈妈需要帮助','请立即联系妈妈，确认她身边是否有人能帮忙。','需要跟进'],['请联系妈妈确认','小安没听清明确的回答，请联系妈妈问一声。','尚未确认'],['设备需要检查','本次未能完成问安。请检查设备，也可以直接联系妈妈。','设备异常'],['正在确认回答','小安正在本机识别。','正在识别']];
let last=null;
function render(d){
 last=d;document.body.dataset.s=d.s;
 $('dot').style.background=d.s===-1?'#a2a2b4':'#188267';$('link').textContent=d.s===-1?'已断开':'小安直连';
 let [t,p,a]=labels[d.s]||['与小安断开了','连接 XiaoAn-Home 后，页面会自动更新。','无法更新'];
 if(d.s===0&&!d.fresh){t='等待雷达连接';p='请检查雷达板的供电和位置。'}
 $('title').textContent=t;$('detail').textContent=p;$('phase').textContent=a;
 $('source').textContent=['—','主动问安','实机测试','实体按键'][d.src]||'—';
 $('ago').textContent=d.src?(d.age<60?'刚刚':Math.floor(d.age/60)+' 分钟前'):'';
 $('seen').textContent=d.got?'已看到，待联系':[4,5].includes(d.s)?'待确认':'—';
 $('ack').hidden=d.got||![4,5].includes(d.s);
}
let misses=0,seq=0,posting=false;
function offline(){
 const prev=last;
 misses++;
 render({s:-1});
 last=prev;
 $('link').textContent=misses===1?'正在重连':'已断开';
 $('title').textContent=misses===1?'正在重新连接小安':'与小安断开了';
 $('detail').textContent='请保持连接 XiaoAn-Home，页面会自动重试。';
 if(prev&&[4,5].includes(prev.s)){
  document.body.dataset.s=prev.s;
  $('title').textContent=prev.s===4?'上次收到求助':'上次问安待确认';
  $('detail').textContent='当前状态无法更新，请先联系妈妈。';
  $('source').textContent=['—','主动问安','实机测试','实体按键'][prev.src]||'—';
  $('seen').textContent=prev.got?'上次已看到，待联系':'回执待核实';
 }
}
async function update(ack=false){
 if(posting || (ack&&(!last||misses||last.got||![4,5].includes(last.s))))return;
 const mine=++seq;
 posting=ack;
 const c=new AbortController(), timer=setTimeout(()=>c.abort(),3000);
 try{
  const r=await fetch(ack?'/seen':'/state',{cache:'no-store',method:ack?'POST':'GET',headers:ack?{'X-BJA':String(last.id)}:{},signal:c.signal});
  if(!r.ok)throw Error();
  const data=await r.json();
  if(!Number.isInteger(data.id)||!Number.isInteger(data.s)||!labels[data.s])throw Error();
  if(mine===seq){misses=0;render(data)}
 }catch{if(mine===seq)offline()}
 finally{clearTimeout(timer);if(mine===seq)posting=false}
}
$('ack').onclick=async()=>{$('ack').disabled=true;await update(true);$('ack').disabled=false};
let task;
async function loop(){
 clearTimeout(task);
 if(document.hidden)return;
 await update();
 clearTimeout(task);
 task=setTimeout(loop,misses===1?450:1300);
}
document.addEventListener('visibilitychange',loop);
window.addEventListener('online',loop);
window.addEventListener('pageshow',loop);
</script></html>
)PAGE";
