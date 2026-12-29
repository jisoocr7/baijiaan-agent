import * as api from './baijiaanApi.js';
export const manual=new URLSearchParams(location.search).has('competition');
const $=s=>document.querySelector(s);
const trusted=u=>u.protocol==='https:'||u.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(u.hostname);
const secure=trusted(location)&&trusted(new URL(api.DEFAULT_BASE_URL));
let pairedId,room,mode,changing=false,checked=false,sequence=0,activeId,refreshUI=()=>{},blocked=false;
const receipts=new Map();
export const allowed=()=>!changing&&!blocked&&(!manual||checked);
export const enabled=()=>manual&&checked&&mode?.enabled===true;
export async function gate(){
 if(!manual)return;
 const main=$('main');
 main.innerHTML='<section class="panel join-room"><h1>比赛联动</h1><p>三端与硬件使用同一个新配对值。刷新后需要重新配对。</p><form><input aria-label="比赛配对值" type="password" autocomplete="off" pattern="[0-9a-f]{32}" maxlength="32" required placeholder="32 位临时配对值"><button class="primary">加入比赛家庭</button></form><button id="new-room">生成并复制新配对值</button><p role="status"></p><a href="demo.html">返回静默演示</a></section>';
 const input=main.querySelector('input'),note=main.querySelector('[role=status]');
 if(!secure){
  main.querySelector('form').remove();$('#new-room').remove();
  note.textContent='当前接口使用公网 HTTP，仅支持静默演示。请从 HTTPS 联动地址进入。';
  return new Promise(()=>{});
 }
 $('#new-room').onclick=async()=>{
  const value=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
  try{await navigator.clipboard.writeText(value);input.value=value;note.textContent='已复制。请在其他端私下配对，勿发到群聊。'}catch{note.textContent='剪贴板不可用，请手动输入配对值。'}
 };
 await new Promise(resolve=>{
  main.querySelector('form').onsubmit=async e=>{
   e.preventDefault();const key=input.value;input.value='';
   const submit=e.target.querySelector('button');submit.disabled=true;
   try{
    const r=await api.pairDemoSession(key);
    if(!r.session_id||!r.competition||typeof r.silent!=='boolean')throw Error();
    room=r;pairedId=String(r.session_id).slice(-6);resolve();
   }catch{submit.disabled=false;note.textContent='配对失败，请检查服务和配对值。'}
  };
 });
}
export async function paired(){const r=room||await api.getDemoSession();room=null;update(r.silent,r.competition);return r.snapshot}
export function mount(demo,redraw){
 refreshUI=redraw;
 if(!manual){
  if(demo)$('.pairing').insertAdjacentHTML('beforeend','<a class="op-entry" href="demo.html?competition">进入比赛联动 →</a>');
  return;
 }
 $('.pair-toggle').remove();$('.pairing').remove();
 $('.rc-meta').insertAdjacentHTML('afterend','<section class="operator"><div><strong id="mode"></strong><span id="expires"></span></div><button id="query-mode">重新查询</button><button id="exit-room">退出配对</button></section>');
 if(demo){
  $('.operator').insertAdjacentHTML('beforeend','<details><summary>操作员授权</summary><form><input type="password" autocomplete="off" aria-label="操作员凭据" minlength="32" maxlength="256" required placeholder="操作员凭据"><button class="primary" id="switch-mode"></button></form><p role="status"></p></details>');
  $('.operator form').onsubmit=change;
 }
 $('#query-mode').onclick=()=>query(activeId);
 $('#exit-room').onclick=()=>{if(!checked||enabled())return;window.dispatchEvent(new Event('pagehide'));api.leaveDemoSession();location.replace('demo.html')};
 setInterval(()=>{
  if(!enabled())return;
  const n=Math.ceil(mode.expires_at-Date.now()/1000);
  if(n<=0){checked=false;paint();refreshUI();query(activeId);return}
  $('#expires').textContent='剩余 '+Math.floor(n/60)+':'+String(n%60).padStart(2,'0');
 },1000);
}
function paint(){
 if(!manual||!$('#mode'))return;
 $('#mode').textContent='配对尾号 '+pairedId+' · '+(!checked?'联动状态待核实':!mode.configured?'测试群未配置':(enabled()?'飞书联动中 · ':'静默 · ')+(mode.group_label||'未指定群'));
 $('#expires').textContent=enabled()?'授权至 '+new Date(mode.expires_at*1000).toLocaleTimeString():'';
 $('.operator').classList.toggle('sending',enabled());
 $('#exit-room').disabled=changing||!checked||enabled();
 $('#query-mode').disabled=changing;
 const btn=$('#switch-mode');
 if(btn){
  btn.disabled=changing||!checked||!mode.configured||!mode.group_label;
  $('.operator input').disabled=btn.disabled;
  if(btn.disabled)$('.operator input').value='';
  btn.textContent=enabled()?'停用联动':'启用 15 分钟';
 }
}
export function update(silent,c){
 if(!manual){if(silent===false){blocked=true;location.replace('demo.html?competition')}return}
 mode=c;
 checked=!!c&&typeof c.configured==='boolean'&&typeof c.enabled==='boolean'&&silent===!c.enabled&&(!c.enabled||c.expires_at*1000>Date.now());
 paint();
}
async function change(e){
 e.preventDefault();
 if(changing||$('#switch-mode').disabled)return;
 const input=$('.operator input'),note=$('.operator p'),off=enabled();
 const password=input.value;input.value='';
 if(!confirm((off?'停用联动，停止后续群推送':'启用后，本家庭的告警和处置会真实发送至')+' · '+mode.group_label+'？'))return;
 changing=true;sequence++;paint();refreshUI();note.textContent='正在核对授权…';
 try{
  await (off?api.deactivateCompetition:api.activateCompetition)(password);
  const r=await api.getDemoSession();update(r.silent,r.competition);
  note.textContent=checked&&enabled()!==off?(off?'已恢复静默。':'已启用，离开前请手动停用。'):'请重新查询授权状态。';
 }catch(err){
  checked=false;note.textContent=({'403':'请核对授权和安全连接。','409':'请检查未结事件、其他家庭占用或旧配对值。','503':'测试群未配置。'})[err.message.match(/HTTP (\d+)/)?.[1]]||'未确认授权结果，请重新查询。';
 }finally{changing=false;paint();refreshUI();if(checked)query(activeId)}
}
export function receive(r){
 if(!r?.alert_id||typeof r.kind!=='string'||typeof r.status!=='string')return;
 const key=r.alert_id+'|'+r.kind;
 if(receipts.get(key)?.status==='sent'&&r.status!=='sent')return;
 if(receipts.get(key)?.status&&r.status==='pending')return;
 receipts.set(key,r);
 if(receipts.size>100)receipts.delete(receipts.keys().next().value);
}
export function clear(){sequence++;activeId=null;receipts.clear()}
export async function query(id){
 activeId=id;if(changing||(!manual&&!id))return;
 const n=++sequence;
 try{
  const r=await Promise.race([api.getDemoNotifications(id),new Promise((_,reject)=>setTimeout(reject,10000))]);
  if(n!==sequence)return;
  update(r.silent,r.competition);
  if(r.notification?.alert_id===id)receive(r.notification);
 }catch{if(n!==sequence)return;if(manual){checked=false;paint()}}
 refreshUI();
}
const kinds={alert:'风险提醒',emergency:'紧急求助',escalation:'告警升级',neighbor_request:'邻居协助',take_over:'家属接手',resolution:'结案'};
export function render(a){
 if(!a)return '';
 const list=[...receipts.values()].filter(r=>r.alert_id===a.alert_id);
 const rows=list.map(r=>{
  const reason=({silent:'静默演示',inactive:'授权失效',rate_limited:'达到群限额',timeout:'请求超时',not_configured:'未配置'})[r.reason];
  const label=({pending:'发送中',sent:'机器人已接收'+(r.sent_at?' · '+new Date(r.sent_at*1000).toLocaleTimeString('zh-CN',{hour12:false}):''),failed:'发送失败或未确认',suppressed:'未发送'})[r.status]||'状态未知';
  return (kinds[r.kind]||'提醒')+' · '+label+(reason?'（'+reason+'）':'');
 });
 return '<div class="delivery" role="status">飞书 · '+(rows.at(-1)||(manual?(!checked?'状态待查询':enabled()?'暂无回执':'静默未发送'):'静默未发送'))+(rows.length>1?'<details><summary>此前通知</summary>'+rows.slice(0,-1).join('<br>')+'</details>':'')+'</div>';
}
