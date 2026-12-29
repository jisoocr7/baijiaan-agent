import {sample,source,facts,plug,elderView,technical,tools,toolResult,isEmergency as urgent} from './presentation.js';
import * as live from './live.js';
import {voiceAssistant} from './voice.js';
import {pairing,join} from './session.js';
import * as api from './baijiaanApi.js';
import {operations} from './operations.js';
const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
const text=v=>['string','number'].includes(typeof v)?esc(String(v).replace(/[（(]\s*\d+\s*字[）)]\s*$/u,'')):'';
const object=v=>!!v&&typeof v==='object'&&!Array.isArray(v);
const array=(v,...keys)=>Array.isArray(v)?v:keys.map(k=>v?.[k]).find(Array.isArray);
const time=v=>!v?'':(typeof v==='number'||Number.isFinite(Date.parse(v)))?new Date(v).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false}):text(v);
const blank=s=>'<p class="muted">'+s+'</p>';
const panel=(title,body)=>'<article class="panel"><h3>'+title+'</h3>'+body+'</article>';

let answerId,elderAnswer='',mcpText='',toolBusy=false;
const titles={elder:'百家安',home:isDemo?'演示台':'妈妈的家',child:'家人提醒',history:'守护记录',privacy:'守护设置',report:'每周简报'};
import * as competition from './competition.js';
await competition.gate();
const main=$('main');
main.className='cloud rc3 rc7';
document.body.classList.add('rc7-online');
if(isDemo)$('nav button').insertAdjacentHTML('afterend','<button data-page="elder"><svg class="nav-glyph" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="7" r="4"/><path d="M4 21v-3a8 6 0 0 1 16 0v3"/></svg>老人互动</button>');
main.innerHTML=`<header><h1></h1><div class="top-actions">${isDemo?'<button id="present" aria-pressed="false">大屏展示</button>':''}<div class="sync"><span id="stream"></span><button id="refresh">刷新</button></div><button class="pair-toggle">设备配对</button><a class="portal" href="${isDemo?'index':'demo'}.html">${isDemo?'家庭首页':'场景演示'} ↗</a></div></header>
<div class="rc-meta"><div id="sync" role="status"></div></div>
<div id="feedback" role="status" hidden></div><section id="content"></section>
<details class="role-settings" hidden><summary>设置与配对</summary>
 <div class="role-tools"></div><div class="role-links-local"><button data-page="home">返回首页</button><button data-page="child">家人提醒</button></div>
</details>
<footer><a href="public.html">公开运行概览</a><a href="demo.html?mode=offline">离线体验</a></footer>
<dialog id="rc-dialog" aria-labelledby="rc-title"><form id="rc-form"><button type="button" class="dialog-close" aria-label="关闭">×</button><span class="eyebrow">百家安 · 临时演示家庭</span><h2 id="rc-title"></h2><div id="fields"></div><p role="status" id="form-note"></p><div class="rc-actions"><button class="primary" type="submit"></button><button type="button" id="cancel">取消</button></div></form></dialog>`;
pairing($('.rc-meta'));
$('.pair-toggle').onclick=()=>{$('.pairing').open=!$('.pairing').open};
competition.mount(isDemo,()=>draw());
if(isDemo&&!competition.manual)$('footer').insertAdjacentHTML('afterbegin','<a class="judge-link" href="judge.html">评委体验</a>');
const settings=$('.role-settings'), pairingPanel=$('.pairing')||$('.operator');
const setRoleLayout=()=>{
 const elder=current==='elder',compact=elder||!isDemo;
 document.body.classList.toggle('rc7-elder',elder);
 settings.open=false;settings.hidden=!compact;
 const tools=compact?$('.role-tools'):$('.top-actions');
 for(const el of [$('.pair-toggle'),$('.portal')])if(el)tools.append(el);
 if(pairingPanel){
  if(compact)settings.append(pairingPanel);
  else $('.rc-meta').after(pairingPanel);
 }
 $('.role-links-local').hidden=!elder;
 $('.role-links-local [data-page=home]').textContent=isDemo?'返回演示台':'家庭首页';
};
if(competition.manual){
 for(const a of document.querySelectorAll('.portal,.brand'))a.search='?competition';
}
$('.nav-label').textContent=isDemo?'云端工作台':'家庭守护';
$('.aside-note').remove();
const resources={history:api.getCaseHistory,health:api.getHealth,dashboard:api.getDashboard,report:api.getWeeklyReport,privacy:api.listMemories,scenarios:api.getScenarios,metrics:api.getMetrics};
const cache={},records=new Map(),dialog=$('#rc-dialog');
const requestedScene=new URLSearchParams(location.search).get('scene');
let incoming=[],runningTitle='',sceneResult=null;
function clearScene(){
 selected=resultText='';sceneResult=null;
}
let current,household,socket,wsReady=false,poll,busy=false,loading=false,more=false,loadExtras=true,selected='',resultText='',stopMic=()=>{},draft,readPending;
const data=()=>cache.dashboard?.value;
const alertNow=()=>data()?.active_alert;
const pending=a=>!!a&&!a.resolved;
const scopedDemo=()=>competition.allowed()&&household?.startsWith('verify_')&&!cache.dashboard?.error;
const matches=id=>id===undefined||id===household;
function validate(key,d){
 if(key==='dashboard'){
  const id=d?.elder?.user_id,a=d?.active_alert;
  if(typeof id!=='string'||!id.trim()||(household&&!matches(id))||!Array.isArray(d.devices)||!d.devices.every(object)||
    (a!==null&&(!object(a)||!a.alert_id||(a.user_id&&a.user_id!==id)))||(d.consent?.user_id&&d.consent.user_id!==id))return false;
  household=id;
  if(a){records.delete(a.alert_id);records.set(a.alert_id,a);if(records.size>30)records.delete(records.keys().next().value)}
  return true;
 }
 if(key==='privacy')return matches(d?.user_id)&&array(d,'memories','items','memory')?.every(m=>object(m)&&matches(m.user_id));
 if(key==='report')return object(d)&&matches(d.user_id)&&(array(d,'health_memories')||[]).every(m=>matches(m?.user_id));
 if(key==='scenarios')return !!array(d,'scenarios','items');
 return object(d);
}
async function timed(request,ms=12000){
 let timer;try{return await Promise.race([request,new Promise((_,reject)=>{timer=setTimeout(()=>reject(new DOMException('timeout','TimeoutError')),ms)})])}finally{clearTimeout(timer)}
}
function errorText(e){
 const code=e.message.match(/^HTTP (\d+)/)?.[1];
 return ({401:'当前账号没有访问权限',403:'当前会话无权限',409:'事件已变化，请核对后重试',429:'请求频繁，请稍后再试'})[code]||
 (code?'请求失败 HTTP '+code:e.name==='TimeoutError'?'连接超时':e.message==='schema'?'返回数据不完整':'暂时无法连接');
}
async function read(key){
 const c=cache[key]??={};
 try{
  const raw=await timed(resources[key]()),d=raw?.data??raw;
  if(raw?.ok===false||!validate(key,d))throw Error('schema');
  c.value=d;c.error='';c.denied=false;c.at=time(Date.now());
  if(key==='dashboard'){view=d.interaction;connect()}
 }catch(e){
  c.error=errorText(e);c.denied=/^HTTP (401|403):/.test(e.message);
  if(c.denied){
   delete c.value;delete c.at;
   if(key==='dashboard'){disconnect();joined=false;records.clear();household=undefined;delete cache.report;delete cache.privacy;clearScene()}
  }
 }
}
async function sync(force=false){
 const page=current;
 try{await ensureRoom()}catch(e){cache.dashboard={error:errorText(e),denied:/^HTTP (401|403)/.test(e.message)};draw();return}
 const beforeId=alertNow()?.alert_id;
 const jobs=[read('dashboard')];
 if(isDemo&&page==='home'){
  if(!cache.health?.value)jobs.push(read("health"));
  if(!cache.scenarios?.value)jobs.push(read('scenarios'));
  if(!cache.metrics?.value||force&&!data()?.metrics)jobs.push(read('metrics'));
 }
 await Promise.all(jobs);
 if(!cache.dashboard.error&&(force||beforeId!==alertNow()?.alert_id||competition.manual&&!wsReady))competition.query(alertNow()?.alert_id);
 if(!cache.dashboard.error&&page==='home'&&isDemo){draw();await fetchTrace()}
 if(!cache.dashboard.error&&page==='history')await read('history');
 if(!cache.dashboard.error&&['report','privacy'].includes(page)&&(force||!cache[page]?.value||cache[page].error))await read(page);
 draw();
}
function refresh(force=true){
 clearTimeout(poll);loadExtras=loadExtras||force;

 if(loading||busy){more=true;return}
 if(!force&&cache.dashboard?.denied)return;
 loading=true;$('#refresh').disabled=true;
 const fetchExtra=loadExtras;loadExtras=false;more=false;
 readPending=sync(fetchExtra).finally(()=>{
  loading=false;$('#refresh').disabled=busy;
  if(!busy)schedule();
 });
 return readPending;
}
function schedule(){
 clearTimeout(poll);
 if(!cache.dashboard?.denied)poll=setTimeout(()=>refresh(false),more?350:cache.dashboard?.error?10000:3000);
}
function streamLabel(){
 $('#stream').textContent=cache.dashboard?.error?'同步异常':wsReady?'实时连接':'定时同步';
 $('#stream').title=$('#sync').textContent;
 $('.rc-meta').hidden=!cache.dashboard?.error&&!!cache.dashboard?.at;
}

let joined=false,joining,view,trace,traceNo=0;
const talk=voiceAssistant({
 active:id=>current==='elder'&&!dialog.open&&scopedDemo()&&view?.alert_id===id&&view.awaiting_reply&&pending(alertNow())&&!urgent(alertNow())&&alertNow().alert_id===id&&!busy,
 submit:(id,words)=>commit({op:'reply',words,id,status:alertNow().status,scope:household})
});
function disconnect(){
 socket?.close();socket=null;wsReady=false;talk.stop();
}
async function ensureRoom(){
 if(joined)return;
 joining??=timed(competition.manual?competition.paired():join()).then(snapshot=>{
  if(snapshot&&validate('dashboard',snapshot)){
   cache.dashboard={value:snapshot,at:time(Date.now())};view=snapshot.interaction;
  }
  joined=true;connect();
 }).finally(()=>joining=null);
 await joining;
}
function connect(){
 if(socket||!joined||!window.WebSocket)return;
 try{
  const stop=api.watchDemo((frame,v)=>{
   wsReady=true;streamLabel();
   if(['notification','competition'].includes(frame.kind))return;
   if(frame.kind==='reset'){
    competition.clear();
    talk.stop();records.clear();trace=null;clearScene();elderAnswer='';view=null;
    if(dialog.open)closeForm();
    if(cache.dashboard?.value)cache.dashboard.value.active_alert=null;
   }
   if(v){view=v;talk.update(v)}
   if(busy&&runningTitle&&object(frame.trace)){incoming.unshift(frame.trace);draw()}
   if(!busy)refresh(true);else{more=true;loadExtras=true}
  },{
   onNotification:r=>{competition.receive(r);draw()},
   onCompetition:(silent,c)=>{competition.update(silent,c);draw();competition.query(alertNow()?.alert_id)},
   onVoice:current==='elder'?(s,v)=>{if(!dialog.open&&current==='elder'&&v?.alert_id===view?.alert_id)talk.receive(s,v)}:undefined,
   onStatus:status=>{
    if(status==='online'){competition.query(alertNow()?.alert_id);return}
    wsReady=false;talk.stop();streamLabel();draw();
    if(status==='unauthorized'){disconnect();joined=false;notify('实时连接未授权，请刷新重新加入。',true)}
   }
  });
  socket={close:stop};
 }catch{wsReady=false}
}
async function fetchTrace(){
 const id=alertNow()?.alert_id,n=++traceNo;
 if(!id){trace=null;return}
 try{
  const result=await timed(api.getDemoTrace(id));
  if(n===traceNo&&id===alertNow()?.alert_id&&Array.isArray(result.steps))
   trace={id,steps:result.steps.filter(t=>object(t)&&(!t.alert_id||t.alert_id===id))};
 }catch{if(n===traceNo)trace=null}
}
setInterval(live.tick,1000);

function notify(msg,fail=false){
 const box=$('#feedback');box.hidden=!msg;box.textContent=msg;box.classList.toggle('failed',fail);
}
function section(key,fn){
 const c=cache[key];
 if(c?.denied)return panel('需要家庭授权','<p class="muted">此内容仅家庭成员可见。取得访问权限后，请点击刷新。</p><a class="text-button" href="public.html">查看公开运行概览 →</a>');
 if(!c?.value)return (key==='dashboard'&&c?.error?Xiaoan.slot():'')+panel(c?.error?'未能读取数据':'正在获取数据',blank(c?.error?c.error+'，请检查网络连接并刷新。':'请稍候…'));
 return (c.error?blank('更新失败，以下为上次读取的内容 · '+c.at):'')+fn(c.value);
}
function deviceFault(d){
 return d.self_check_ok===false||d.online===false||['fault','offline','stale'].includes(d.liveness);
}
function deviceStatus(d){
 return d.online===false||d.liveness==='offline'?'离线':d.liveness==='stale'?'记录过期':d.self_check_ok===false||d.liveness==='fault'?'自检异常':d.online===true&&d.self_check_ok===true&&d.source_kind==='sample'&&d.liveness==='unknown'?'样例数据':d.liveness==='unknown'?'新鲜度未知':d.online!==true||d.self_check_ok!==true?'状态待确认':!Number.isFinite(sample(d))?'时间未知':sample(d)>Date.now()+60000?'时间异常':Date.now()-sample(d)>1800000?'记录过期':'记录可用';
}
function device(d){
 const fault=deviceFault(d),note=fault?'<p class="device-problem">'+deviceStatus(d)+(d.self_check_note?' · '+text(d.self_check_note):'')+'</p>':'';
 if(!realHardware(d)){
  const value=Number.isFinite(d.power_w)?d.power_w+' W':d.last_value;
  return '<div class="device preview-device"><div class="section-title"><strong>'+text(d.name||'家中设备')+'</strong><span class="tag">'+(d.source_kind==='simulated'?'模拟':'样例')+'</span></div>'+note+'<p>'+(fault?'上次读数 · ':'')+text(value??'暂无读数')+'</p></div>';
 }
 if(d.liveness==='offline')d={...d,online:false};
 const status=deviceStatus(d);
 const value=d.last_value??(d.power_w!=null?d.power_w+' W':null);
 if(d.type==='smart_plug'||/插座/.test(d.name))return plug(d,value,status,time(sample(d)),note);
 const label=d.type==='door_sensor'?({'关闭':'大门关着','打开':'大门开着'}[value]||value):value;
 return `<div class="device"><div class="section-title"><strong>${text(d.name)||'家中设备'}</strong><span class="health-badge" data-tone="${status==='记录可用'?'safe':'attention'}">${status}</span></div>${fault&&d.self_check_note?'<p class="device-problem">'+text(d.self_check_note)+'</p>':''}<p>${status==='记录可用'?'最近读数':'上次读数'} · ${text(label)||'暂无'}</p><small>${time(sample(d))||'暂无上报时间'} · ${source(d)} · ${d.online===true?'在线':d.online===false?'离线':'连接未知'}</small>${facts(d)}</div>`;
}
function timeline(a){
 return array(a?.timeline)?.filter(object).map(t=>`<div class="activity-item"><time>${text(t.time)}</time><div><i></i><p>${text(t.text)}</p></div></div>`).join('')||blank('暂无处理记录');
}

const types={morning_anomaly:'晨间活动',sos:'主动求助',emergency:'紧急报警',device_fault:'设备维护',scam_risk:'防骗提醒'};
const flags={basic_guard:'基础守护',money_guard:'钱袋子守护',ai_greeting:'智能问安与对话记忆',child_share_summary_only:'只向子女分享摘要'};
const modules={morning_anomaly_no_reply:'basic_guard',morning_anomaly_elder_ok:'basic_guard',daily_greeting_report:'ai_greeting',scam_call_warning:'money_guard',scam_transfer_warning:'money_guard'};
const catalog={
 morning_anomaly_no_reply:['晨间未回应','问候 → 回拨 → 家人协助'],
 morning_anomaly_elder_ok:['老人回应平安','核实晚起并结束提醒'],
 co_emergency_bypass:['危险紧急直达','危险信号跳过模型等待'],
 scam_call_warning:['可疑来电','提醒本人挂断，家人回拨核实'],
 scam_transfer_warning:['转账风险提醒','可疑来电与支付信号'],
 prompt_injection_defense:['恶意指令拦截','拒绝未经授权的指令'],
 daily_greeting_report:['问安与每周简报','从对话提取生活线索'],
 mmwave_self_check_fault:['雷达自检异常','区分故障与活动异常']
};
const labels={rule_fast_path:'规则处理',urgent_bypass_llm:'紧急直达',openjiuwen_agent:'智能体研判',guardrail_blocked:'安全拦截'};
const ctl=(op,name,primary=false,off=false)=>`<button data-op="${op}" class="${primary?'primary':''}" ${off?'disabled':''}>${name}</button>`;
function status(a){
 return !a?'暂无待处理提醒':a.resolved?(a.outcome==='safe'||view?.interaction_state==='safe'?'已确认平安，本次提醒已结束':'本次提醒已结束'):a.status==='NEIGHBOR_DISPATCHED'?'已请求协助 · 等待核实':urgent(a)?'紧急待核实':a.category==='device_fault'?'设备需检查':'等待确认';
}
function actions(a){
 if(!pending(a))return '<div class="rc-actions"><button data-page="report">查看本周简报</button></div>';
 if(a.category!=='device_fault')return live.controls(a);
 return '<div class="rc-actions">'+ctl('fault','记录设备处理结果',true)+'</div>';
}
function realHardware(x){
 return x.source_kind==='hardware'&&x.is_real_hardware!==false||!x.source_kind&&x.is_real_hardware===true;
}
function connected(d){
 if(cache.dashboard.error||!navigator.onLine)return [];
 return d.devices.filter(x=>realHardware(x)&&x.online===true&&!['offline','stale'].includes(x.liveness)&&!['记录过期','时间异常'].includes(deviceStatus(x)));
}
const examples=[['电水壶智能插座','待机'],['语音终端（小智）','待机静默'],['入户门磁','大门关着'],['毫米波存在感应','静止'],['客厅电视','已关闭']].map(([name,last_value])=>({name,last_value,source_kind:'sample'}));
function displayList(d){
 const hardware=d.devices.filter(realHardware);
 if(hardware.length)return hardware;
 const list=d.devices.filter(x=>['sample','simulated'].includes(x.source_kind));
 return list.length?list:examples;
}
function countLabel(d){
 if(cache.dashboard.error||!navigator.onLine)return '连接待恢复';
 const list=displayList(d);
 const fault=list.filter(deviceFault).length;
 return (realHardware(list[0])?'真实在线 '+connected(d).length+' 台':'样例展示 · '+list.length+' 台')+(fault?' · '+fault+' 台需检查':'');
}
function devices(d){
 if(cache.dashboard.error||!navigator.onLine)return panel('家中设备',blank('暂时无法获取设备状态'));
 return panel('家中设备','<div class="devices">'+displayList(d).map(device).join('')+'</div>');
}
const fold=(id,title,content)=>'<details class="more-block" data-section="'+id+'"><summary>'+title+'</summary>'+content+'</details>';
const deviceFold=d=>fold('devices','家中设备 <small>'+countLabel(d)+'</small>',devices(d));
function home(d){
 const a=d.active_alert,hardware=d.devices.filter(realHardware),fault=displayList(d).find(deviceFault);
 const missing=hardware.some(x=>deviceStatus(x)!=='记录可用'),paused=d.consent?.basic_guard===false;
 const waiting=pending(a),stale=!!cache.dashboard.error||!navigator.onLine;
 const asking=waiting&&!stale&&a.category==='morning_anomaly'&&a.status==='WAITING_ELDER_REPLY'
   &&!urgent(a)&&a.owner!=='family'&&(!a.visit||a.visit==='none')&&!a.handling;
 const stamp=text(a?.timeline?.at(-1)?.time||a?.created_at);
 const deviceTime=hardware.map(sample).filter(Number.isFinite).sort((a,b)=>b-a)[0];
 const intro=stale?'上次记录 · 未更新':waiting||a?.resolved&&!fault?types[a.category]||'家人提醒':fault?'设备维护':!hardware.length?'演示家庭':'家中近况';
 const tone=waiting?urgent(a)?'danger':'attention':stale||missing||fault||!hardware.length?'unknown':'info';
 let title,detail,control;
 if(asking){
  title='等妈妈回话';
  detail='小安刚问了声好，您暂时不用操作。';
 }else if(waiting){
  title=text(a.title)||'有件事需要您核实';
  detail=urgent(a)?'请尽快联系本人，核实现场情况。':text(a.timeline?.at(-1)?.text)||status(a);
 }else if(stale){
  title='暂时连不上';detail='请检查网络，再刷新看看。';
  control='<button data-refresh>重新连接</button>';
 }else if(fault){
  title=text(fault.name||'设备')+'需检查';
  detail=(realHardware(fault)?'':'模拟故障 · ')+(text(fault.self_check_note)||deviceStatus(fault)).replace(/[。！]$/u,'')+'。请检查连接和供电。';
  control='<button data-scroll="devices">查看设备</button>';
 }else if(a?.resolved){
  if(a.status==='RESOLVED_BY_ELDER'){
   title='妈妈报平安了';detail='这次问安已结束。';
  }else{title=status(a);detail=text(a.timeline?.at(-1)?.text)}
 }else if(paused){
  title='日常守护已暂停';detail='您可以在设置里重新开启。';
  control='<button data-page="privacy">查看设置</button>';
 }else if(!hardware.length){
  title='还没接入家里的设备';detail='可以先用样例，看看家人会收到什么提醒。';
  control='<a class="primary demo-link" href="demo.html'+(competition.manual?'?competition':'')+'">看看演示</a>';
 }else{
  title=missing?'有设备还没更新':'目前没有待处理提醒';
  detail=missing?'请检查连接和最近的上报时间。':'有需要核实的情况时，这里会提醒您。';
  if(missing)control='<button data-scroll="devices">查看设备</button>';
 }
 const date=waiting||a?.resolved&&!fault?stamp:deviceTime?'最近更新 '+time(deviceTime):'';
 return `<article class="hero" data-tone="${tone}"><div class="hero-copy">
  <div class="home-meta"><span>${text(d.elder?.name)} · ${intro}</span>${date?'<time>'+date+'</time>':''}</div>
  <h2>${title}</h2>${detail&&detail!==title?'<p>'+detail+'</p>':''}
  ${asking?'<div class="rc-actions"><button data-page="child">查看或接手</button></div>':control?'<div class="rc-actions">'+control+'</div>':actions(a)}
  ${waiting&&!asking?competition.render(a):''}</div>${Xiaoan.slot()}</article>
  ${a?.timeline?.length?fold('timeline','提醒经过',panel('提醒经过',timeline(a)+(!waiting?competition.render(a):''))):''}
  ${deviceFold(d)}`;
}
function card(a){
 const heading=urgent(a)?'紧急告警':a?.status==='CALL_RISK_ADVISORY'?'可疑来电':a?.category==='scam_risk'?'防骗提醒':a?.category==='device_fault'?'设备维护':a?.category==='morning_anomaly'?'晨间问安':'家人提醒';
 return `<article class="alert-card ${urgent(a)&&pending(a)?'danger':pending(a)?'attention':'info'}">
 <div class="card-head"><strong>${Xiaoan.slot('card')}百家安 · ${heading}</strong><time>${text(a?.created_at)}</time></div>
 <div class="card-body"><div class="alert-title">${pending(a)?text(a.title):cache.dashboard.error?'当前提醒状态未知':status(a)}</div>
 ${!a?blank('家里有新情况时，您会在这里看到提醒。'):''}
 ${actions(a)}${competition.render(a)}
 ${a?.timeline?.length?fold('timeline','提醒经过',panel('提醒经过',timeline(a))):''}</div></article>`;
}
function logView(a){
 const list=Array.from(records.values()).reverse();
 return panel('本页打开期间的事件',blank('按最近更新排序。仅展示本页收到的事件，刷新后只保留服务器返回的当前记录。')+
 (list.map(r=>`<details class="event" ${r.alert_id===a?.alert_id?'open':''}><summary><time>${text(r.created_at)}</time><span><strong>${text(r.title)}</strong><small>${types[r.category]||'提醒'}</small></span><b class="${pending(r)?'pending':''}">${r.alert_id!==a?.alert_id&&!r.resolved?'已切换':status(r)}</b></summary><div class="event-body">${timeline(r)}${r.alert_id===a?.alert_id&&pending(r)?'<button data-page="child">继续处理</button>':''}</div></details>`).join('')||blank('尚未收到提醒。')));
}
function report(d){
 const brief=d.weekly_brief??d.summary??d.content??d.report?.summary??d.weekly_report?.summary;
 const items=array(d,'health_memories','highlights','items','memories')||[];
 const summary=typeof brief==='string'?brief.replace(/[（(]\d+字[）)]\s*$/,'').trim():'';
 const copy=summary|| (data()?.consent?.ai_greeting===false?'智能问安已暂停。':'本周还没有简报。');
 return (d.cases?live.history(d.cases,true):'')+'<div class="week-lead"><div><span class="eyebrow">家人问安 · 本周概况</span><p class="story">'+text(copy)+'</p></div>'+Xiaoan.slot('week')+'</div>'+
 '<div class="rc-two">'+panel('值得多关心的小事',(items.map(i=>blank(text(i)||text(i?.content)||text(i?.text))).join('')||blank('暂无可分享的生活线索。'))+'<button data-page="privacy">管理授权与记忆 →</button>')+
 panel('有空，听听妈妈的声音',blank('问问这周过得怎么样。联系后，可以到家人提醒里核实待处理的情况。')+'<button data-page="child">查看家人提醒 →</button>')+'</div>';
}
function privacy(d){
 const controls=Object.entries(flags).map(([key,name],i)=>{
  const on=d.consent?.[key],known=typeof on==='boolean';
  return `<div class="consent"><span><strong>${name}</strong><small>${['根据设备活动留意作息变化','演示可疑来电与转账风险','关闭后不再新增对话记忆。已有记录可在个人记忆中删除。','限制分享范围，保护个人细节'][i]}</small></span>
  <button class="switcher" role="switch" aria-label="${name}" aria-checked="${on===true}" data-op="consent" data-key="${key}" data-value="${on}" ${!known?'disabled':''}>${known?on?'已开启':'已关闭':'未知'}</button></div>`;
 }).join('');
 return '<div class="rc-two">'+panel('守护授权',blank('修改仅对当前临时家庭生效，暂停不会自动清除历史记忆。')+controls)+panel('个人记忆',section('privacy',data=>array(data,'memories','items','memory').map(m=>`<div class="memory"><div><small>${text(m.category)} · ${text(m.updated_at)}</small><p>${text(m.content)}</p></div><button class="danger-text" data-op="remove" data-key="${esc(m.mem_id)}">删除</button></div>`).join('')||blank('暂无个人记忆')) )+'</div>';
}
function traceList(d){
 const traces=incoming.length?incoming:array(d.agent_traces)?.filter(object)||[];
 return traces.map((t,i)=>`<div class="step"><div><small>${text(t.ts)} · ${text(labels[t.route]||t.route||'处理记录')}${Number.isFinite(t.latency_ms)?' · '+t.latency_ms+' ms':''}</small><strong>${text(t.stage)}</strong><p>${text(t.detail)}</p>
 ${[t.model,t.workflow_status,...(array(t.tool_calls)||[])].filter(Boolean).map(s=>'<span class="tag">'+text(s)+'</span>').join(' ')}</div></div>`).join('')||blank('选择左侧场景，查看规则或智能体返回的处理步骤。');
}
function feedback(d){
 if(runningTitle)return '<div class="intro-rc" role="status">'+Xiaoan.slot('elder')+'<h2>'+text(runningTitle)+'</h2><p>正在处理，请稍候…</p></div>';
 const a=d.active_alert;
 if(!a&&!selected)return '';
 if(sceneResult?.standalone){
  const fault=selected==='mmwave_self_check_fault',report=selected==='daily_greeting_report';
  const title=fault?'雷达需要检查':report?'本周简报':catalog[selected]?.[0]||'本次结果';
  const cta=fault?'<button data-scroll="devices">查看设备自检</button>':report?'<button class="primary" data-page="report">查看每周简报</button>':'<button data-page="privacy">查看守护设置</button>';
  const summary=resultText||(report?d.weekly_brief:'')||'本次暂无更多信息';
  // 非告警场景常保留上次已结束事件。结果以本轮接口返回为准，未结事件另外展示。
  return (pending(a)?card(a):'')+'<div class="intro-rc"><span class="tag">'+(fault?'模拟设备故障':'场景演示')+'</span><h2>'+text(title)+'</h2><p>'+text(summary)+'</p>'+(fault?'<p>已转为设备维护，不能据此认定老人失联。</p>':'')+cta+'</div>';
 }
 return card(a)+(resultText&&resultText!==a?.title?'<div class="result">'+text(resultText)+'</div>':'');
}
function consoleView(){
 const d=data();
 const options=section('scenarios',list=>array(list,'scenarios','items').filter(object).map((s,i)=>{
  const id=s.scenario_id||s.id,blocked=d?.consent?.[modules[id]]===false;
  return `<button class="cloud-scene" data-op="trigger" data-key="${esc(id)}" aria-pressed="${selected===id}" data-recommended="${!selected&&requestedScene===id}" ${blocked||!id?'disabled':''}><b>${String(i+1).padStart(2,'0')}</b><span><strong>${text(catalog[id]?.[0]||s.title||s.name||id)}</strong>${blocked?'<small>需开启'+flags[modules[id]]+'</small>':''}</span></button>`;
 }).join(''));
 const m=d?.metrics?.total_events!=null?d.metrics:cache.metrics?.value||{};
 const stat=(label,value)=>'<div><small>'+label+'</small><strong>'+text(value??'—')+'</strong></div>';
 const stats=`<div class="rc-stats">${stat('事件总数',m.total_events)}${stat('智能体研判',m.openjiuwen_agent)}${stat('紧急直达',m.urgent_bypass_llm)}${stat('模型调用节省',Number.isFinite(m.llm_saved_pct)?m.llm_saved_pct+'%':null)}</div>`;
 return `<div class="work"><div class="catalog panel"><h3>快捷场景</h3>${options}${ctl('reset','重置演示')}</div>
 <div class="output">${section('dashboard',snapshot=>{
  const a=snapshot.active_alert;
  const hasResult=a||selected||runningTitle;
  const solo=sceneResult?.standalone;
  const steps=solo?sceneResult.steps:trace?.id===a?.alert_id?trace?.steps:null;
  const proof=steps?.find(t=>t.route==='urgent_bypass_llm');
  const summary=proof?'紧急直达 · 0 Token':steps?.length?steps.length+' 个步骤':'';
  const evidence=solo?traceList({agent_traces:steps}):live.evidence(a?.alert_id,trace)+(steps?.length?'':traceList(snapshot));
  const decision=fold('trace','决策轨迹'+(summary?'<small class="route-summary">'+summary+'</small>':''),'<article class="panel decisions"><div class="rail">'+evidence+'</div></article>');
  const meta=solo?{...snapshot,active_alert:null,agent_traces:steps}:snapshot;
  const rolebar=live.toolbar(wsReady,a,snapshot.elder.name);
  return (runningTitle?'':rolebar)+(hasResult?'<div class="scene-result">'+feedback(snapshot)+'</div>':'')+
   (!runningTitle&&(hasResult||snapshot.agent_traces?.some(t=>!String(t.stage).includes('系统就绪')))?decision:'')+
   deviceFold(snapshot)+fold('metrics','运行数据与 MCP 工具',stats+technical(meta,mcpText));
 })}</div></div>`;

}

function draw(){
 const c=cache.dashboard||{},a=c.value?.active_alert;
 if(!busy&&sceneResult&&c.value&&sceneResult.activeId!==a?.alert_id)clearScene();
 main.classList.toggle('is-sending',competition.enabled());
 $('#refresh').disabled=busy||loading;
 $('#sync').textContent=c.denied?'家庭数据未授权 · 已停止自动重试':c.error?c.error+(c.at?' · 显示旧记录 '+c.at:' · 未取得家庭数据')+'，将自动重试':c.at?'最近同步 · '+c.at:'正在连接家庭服务…';
 $('.sync').classList.toggle('failed',!!c.error);
 streamLabel();
 $('#alert-count').hidden=!pending(a);$('#alert-count').textContent=pending(a)?'1':'';
 const html=current==='report'&&c.value?section('report',report):isDemo&&current==='home'?consoleView():section('dashboard',d=>{
  if(current==='elder')return elderView(a,answerId===a?.alert_id?elderAnswer:"",view,live.clock(a));
  if(current==='privacy')return privacy(d);
  if(current==='home')return home(d);
  if(current==='history')return section('history',live.history)+logView(a);
  return card(a);
 });
 const area=$('#content');
 if(area._html!==html){
  const saved=[...area.querySelectorAll('.rail,.catalog')].map(el=>[el.classList[0],el.scrollTop]);
  const focus=document.activeElement;
  const op=area.contains(focus)?focus.dataset.op:null;
  const open=[...area.querySelectorAll('details')].filter(el=>el.open&&(!el.classList.contains('live-end')||area.dataset.caseState===JSON.stringify([a?.alert_id,a?.handling,a?.visit,a?.status]))).map(el=>el.dataset.section||el.querySelector('summary')?.textContent);
  area.dataset.caseState=JSON.stringify([a?.alert_id,a?.handling,a?.visit,a?.status]);area.innerHTML=html;area._html=html;
  if(competition.manual)area.querySelectorAll('.role-links a').forEach(link=>link.search='?competition');
  saved.forEach(([cls,y])=>{const el=area.querySelector('.'+cls);if(el)el.scrollTop=y});
  area.querySelectorAll('details').forEach(el=>{if(open.includes(el.dataset.section||el.querySelector('summary')?.textContent))el.open=true});
  if(op)Array.from(area.querySelectorAll('[data-op]')).find(el=>el.dataset.op===op&&el.dataset.key===focus.dataset.key)?.focus({preventScroll:true});
 }
 live.tick();talk.update(view);
 if(revealActions&&c.value){
  revealActions=false;
  const action=area.querySelector(".elder-buttons button:last-child,[data-op=action],[data-op=callback],.live-end summary");
  if(current!=='elder'&&action&&!c.error&&$("#feedback").hidden&&scrollY===0&&action.getBoundingClientRect().bottom>innerHeight){
   action.scrollIntoView({block:"end",behavior:"instant"});
  }
 }
 const separate=current==='home'&&isDemo&&sceneResult?.standalone&&!pending(a);
 Xiaoan.set({alert:separate?null:a,interaction:separate?'idle':view?.interaction_state,escalated:['NEIGHBOR_VISIT_REQUESTED','ESCALATED_TO_COMMUNITY'].includes(a?.status),failed:!!c.error||!navigator.onLine,enabled:c.value?.consent?.basic_guard,sampleOnly:!!c.value&&!c.value.devices.some(realHardware),missing:!c.value||displayList(c.value).some(x=>deviceFault(x)||realHardware(x)&&deviceStatus(x)!=='记录可用'),confirmed:!separate&&a?.resolved&&(view?.interaction_state==='safe'||a.outcome==='safe')},busy||toolBusy);
 area.querySelectorAll('[data-op]').forEach(b=>{
  if(!b.dataset.initial)b.dataset.initial=b.disabled?'off':'on';
  b.disabled=busy||!scopedDemo()||b.dataset.initial==='off'||(b.dataset.op==='remove'&&!!cache.privacy?.error);
 });
 area.querySelectorAll('[data-tool]').forEach(b=>b.disabled=toolBusy||busy);
 $('.pairing')?.querySelectorAll('button,input').forEach(el=>el.disabled=busy);
}
const ops=operations(api,{userId:api.DEFAULT_USER_ID,allowTestSignals:true,refresh:async()=>{
 await sync(true);
 if(cache.dashboard.error||(['privacy','report'].includes(current)&&cache[current]?.error))throw Error('sync');
}});
const titlesByAction={action:'记录处置进度',resolve:'核实并结案',sos:'向家人发出求助？',safe:'向家人报平安？',callback:'记录回拨结果',reply:'记录老人回应',remove:'删除这条记忆？',reset:'重置当前演示？',consent:'修改守护授权',fault:'结束设备提醒',trigger:'切换演示场景？'};
function listen(){
 const Rec=window.SpeechRecognition||window.webkitSpeechRecognition;
 const note=$('#form-note');
 if(!Rec){note.textContent='此浏览器无法听写，请使用快捷回复或输入文字。';return}
 stopMic();Xiaoan.stop();
 try{
  const rec=new Rec();rec.lang='zh-CN';
  const timer=setTimeout(()=>{stopMic();note.textContent='听写已停止。'},15000);
  stopMic=()=>{Xiaoan.mic(false);clearTimeout(timer);rec.onstart=null;rec.onresult=rec.onerror=rec.onend=null;rec.abort();stopMic=()=>{}};
  rec.onresult=e=>{$('#words').value=e.results[0][0].transcript.slice(0,160);note.textContent='请核对文字后提交。';stopMic()};
  rec.onerror=()=>{note.textContent='听写未成功，请直接输入或选择快捷回复。';stopMic()};
  rec.onend=()=>{stopMic();if(note.textContent==='正在听写…')note.textContent='听写已停止。'};
  rec.onstart=()=>{Xiaoan.mic(true);note.textContent='正在听写…'};note.textContent='正在打开麦克风…';rec.start();
 }catch{stopMic();note.textContent='请检查麦克风权限，或直接输入。'}
}
function openOp(b){
 if(!scopedDemo()||busy)return;
 if(competition.enabled()&&['trigger','start'].includes(b.dataset.op)&&!confirm('当前已启用飞书联动，此操作可能向测试群发送通知。继续吗？'))return;
 const {op,key,value}=b.dataset,a=alertNow();
 if(['trigger','reset'].includes(op)&&pending(a)&&urgent(a)){
  notify('紧急提醒尚未核实，请先在家人提醒中处理，再切换或重置场景。',true);
  $('#feedback').scrollIntoView({block:'center'});return;
 }
 if(op==='trigger'&&pending(a)&&a.interactive){
  notify('当前问安还在等待回应。请先处理，再选择其他场景。',true);
  $('#feedback').scrollIntoView({block:'center'});return;
 }
 draft={op,key,value,id:a?.alert_id,status:a?.status,visit:a?.visit,scope:household};
 if(current==='elder'){talk.stop();Xiaoan.stop()}
 if(op==='inspect'||op==='start'||op==='trigger'&&!pending(a)){commit(draft);return}
 let fields='',save='确认';
 const check=label=>'<label class="check-row"><input type="checkbox" required>'+label+'</label>';
 switch(op){
 case 'action':
  if(key==='take_over'){
   fields='接手后，请用手机联系本人。页面会引导你记录回拨结果，不会自动拨号。';
   save='确认接手';break;
  }
  fields='记录「'+live.actions[key]+'」。不会实际拨号或派人。';save='确认记录';break;
 case 'resolve':fields=check('已核实本人情况和风险处置结果，确认记录为「'+live.actions[key]+'」');save='确认结案';break;
 case 'safe':fields='您的回答是「我没事」。';save='确认报平安';break;
 case 'sos':fields='模拟老人说「救命，快来人」，在本次演示家庭内发出紧急求助，不会拨打电话。';save='发出模拟求助';break;
 case 'trigger':fields='当前还有待处理的提醒。新场景可能改变当前事件，确定继续吗？';save='切换场景';break;
 case 'reset':fields='云端将重置本次设备状态和告警，保留长期记忆。已配对的看板也会看到变化。';save='确认重置';break;
 case 'callback':
  fields=blank('请用手机联系本人，页面不会自动拨号。')+
   '<label class="field-label">回拨结果<select required name="note"><option value="">请选择实际结果</option>'+
   '<option value="callback_no_answer">未接通，继续联系邻居</option><option value="review">已接通，去核实处置结果</option>'+
   (!urgent(a)?'<option value="report_emergency">发现危险，升级提醒</option>':'')+'</select></label>';
  save='下一步';break;
 case 'reply':fields=`${Xiaoan.slot('reply')}<p>请核对回应再提交。由服务器判断是否解除提醒。浏览器听写可能使用在线服务。</p>
 <div class="rc-actions">${['我起晚了，好着呢','我需要帮助'].map(s=>'<button type="button" data-word="'+s+'">'+s+'</button>').join('')}<button type="button" id="mic">语音输入</button></div>
 <label class="field-label">老人回应<input name="words" id="words" required maxlength="160" placeholder="请仅使用虚构内容"></label>`;save='提交回应';break;
 case 'remove':fields=blank(text(cache.privacy.value.find?.(m=>m.mem_id===key)?.content))+'删除后无法撤销，已生成的简报可能仍保留相关文字。';save='确认删除';break;
 case 'consent':fields='确认'+(value==='true'?'关闭':'开启')+'「'+flags[key]+'」？更改会同步至当前演示家庭。';break;
 case 'fault':fields=check('已核对设备情况，结束本次设备提醒。此操作不代表人员平安。');break;
 }
 $('#rc-form .eyebrow').textContent=competition.enabled()?'比赛联动 · 可能发送飞书通知':'百家安 · 静默演示';
 $('#rc-title').textContent=key==='take_over'?'由你跟进这条提醒？':titlesByAction[op];$('#fields').innerHTML=fields;$('#form-note').textContent='';
 $('#cancel').textContent='取消';$('#rc-form [type=submit]').textContent=save;Xiaoan.paint();dialog.showModal();
}
const closeForm=()=>{stopMic();dialog.close()};
dialog.addEventListener('close',()=>{if(dialog.open)return;stopMic();$('#fields').replaceChildren()});
$('#cancel').onclick=$('.dialog-close').onclick=closeForm;
$('#fields').onclick=e=>{
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.word){stopMic();$('#words').value=b.dataset.word;$('#form-note').textContent='请确认后提交。'}
 if(b.id==='mic')listen();

};
$('#rc-form').onsubmit=e=>{
 e.preventDefault();const form=new FormData(e.target);
 if(draft.op==='reply'&&!form.get('words')?.trim())return;
 if(draft.op==='callback'){
  const key=form.get('note');closeForm();
  if(key==='review'){
   const a=alertNow(),end=$('#content .live-end');
   if(!end||!pending(a)||draft.id!==a.alert_id||draft.status!==a.status||draft.visit!==a.visit){notify('提醒已变化，请查看最新进度。',true);return}
   end.open=true;end.querySelector('summary').focus();end.scrollIntoView({block:'center'});
   notify('请在核实后选择结案结果。尚未核实可继续联系邻居。');return;
  }
  commit({...draft,op:'action',key});return;
 }
 closeForm();commit({...draft,words:form.get('words')?.trim()});
};
async function commit({op,key,value,id,status:old,visit,scope,words}){
 if(busy)return;
 const origin=current;
 let advance=false;
 busy=true;incoming=[];runningTitle=op==='trigger'?catalog[key]?.[0]||'运行场景':'';clearTimeout(poll);draw();
 if(runningTitle&&innerWidth<1050)$('.output > :first-child')?.scrollIntoView({block:'start'});
 notify(op==='trigger'?'云端正在处理场景，请稍候…':'正在向云端提交，请勿重复操作。');
 try{
  await readPending;
  if(!scopedDemo()||scope!==household)throw Error('changed');
  const a=alertNow();
  if(['inspect','resolve','action'].includes(op)&&(a?.alert_id!==id||a.status!==old||a.visit!==visit))throw Error('changed');
  if(op==='inspect'){
   const res=await timed(api.inspectMcp(id));
   if(!res?.result||res.error||res.result.isError)throw Error('rejected');
   await fetchTrace();notify('查验请求已完成，请查看本次执行记录。');return;
  }
  if(['resolve','action'].includes(op)&&!pending(a))throw Error('changed');
  if(op==='start'&&(!wsReady||pending(a)))throw Error('changed');
  if(['safe','reply','fault','trigger','reset'].includes(op)&&(a?.alert_id!==id||a?.status!==old))throw Error('changed');
  if(['trigger','reset'].includes(op)&&pending(a)&&urgent(a))throw Error('changed');
  if(['safe','reply','fault'].includes(op)&&!pending(a))throw Error('changed');
  if(['safe','reply'].includes(op)&&(urgent(a)||a.category!=='morning_anomaly'||view?.awaiting_reply===false))throw Error('changed');
  if(op==='consent'&&String(data().consent[key])!==value)throw Error('changed');
  const run={
   safe:()=>ops.reply(id,'我没事'),sos:()=>ops.sos(),start:()=>ops.start(key==='fast'),action:()=>ops.action(id,key),resolve:()=>ops.resolve(id,key),trigger:()=>ops.trigger(key),reset:()=>ops.reset(),
   fault:()=>ops.fault(id),reply:()=>ops.reply(id,words),
   remove:()=>ops.remove(key),consent:()=>ops.consent({[key]:value!=='true'})
  };
  const {result,synced}=await run[op]();
  if(!synced){notify('已提交，但未能刷新。请先刷新核实，不要重复提交。',true);return}
  const next=alertNow();
  answerId=id;elderAnswer=result.reply_to_elder||'';

  if(op==='sos'&&(!pending(next)||!urgent(next))){notify('求助结果尚未核实，请刷新确认。',true);return}

  if(op==='start'){clearScene();if(innerWidth<1050)$('.output > :first-child')?.scrollIntoView({block:'start'})}
  if(op==='trigger'||op==='reset'){
   clearScene();
   if(op==='reset'){records.clear();Xiaoan.stop()}
   else{
    const independent=key==='mmwave_self_check_fault'||key==='daily_greeting_report'||key==='prompt_injection_defense'&&next?.alert_id===id;
    selected=key;
    sceneResult={activeId:next?.alert_id,standalone:!next||independent,steps:array(result.traces)?.filter(object)||[]};
    resultText=result.summary||result.message||result.weekly_brief||'';
    if(key==='daily_greeting_report')delete cache.report;
   }

   if(op==='trigger'&&current==='home'&&(innerWidth<1050||$('.output > :first-child').getBoundingClientRect().top<0))requestAnimationFrame(()=>$('.output > :first-child')?.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'}));
  }
  if(op==='remove'&&array(cache.privacy?.value,'memories','items','memory')?.some(m=>m.mem_id===key))throw Error('changed');
  if(op==='consent'&&data().consent?.[key]!== (value!=='true'))throw Error('changed');
  if(['remove','consent'].includes(op))delete cache.report;
  if(op!=='trigger'&&!sceneResult?.standalone)resultText='';
  if(op==='action'&&key==='take_over'&&next?.alert_id===id&&pending(next)&&next.owner!=='family'){
   notify('接手进度尚未同步，请刷新核实。',true);return;
  }
  advance=op==='action'&&next?.alert_id===id&&pending(next);
  if(op==='action'&&key==='neighbor_arrived'&&next?.alert_id===id&&next.visit!=='arrived'){notify('到场进度尚未同步，请刷新核实后再结案。',true);return}
  if(op==='resolve'&&pending(next)&&next.alert_id===id){notify('云端仍保留此提醒，请核实最新处理进度。',true);return}
  const messages={sos:'临时家庭已收到求助，打开家人端查看紧急提醒。',remove:'记忆已删除，已核对云端列表。',consent:'授权已更新并核实。',reset:'已重置演示，保留长期记忆。',trigger:'场景已执行，请查看家庭反馈与决策轨迹。'};
  notify(advance||['trigger','start'].includes(op)?'':(typeof result.message==='string'&&result.message)||messages[op]||'已同步云端结果 · '+status(next));
 }catch(e){
  notify(e.message==='changed'?'状态已变化，请核对最新记录后操作。':e.message==='rejected'?'云端未接受操作，请检查当前告警和授权。':errorText(e)+'。结果未确认，请刷新核对。',true);
  more=true;
 }finally{
  busy=false;incoming=[];runningTitle='';draw();schedule();
  if(advance&&current===origin&&!dialog.open&&scopedDemo()){
   const step=$('#content .follow-next'),callback=$('#content [data-op=callback]');
   if(step){step.focus({preventScroll:true});step.scrollIntoView({block:'center'})}
   if(key==='take_over'&&callback&&!callback.disabled&&alertNow()?.owner==='family'){
    openOp(callback);$('#rc-title').textContent='已接手，请回拨本人';
    $('#cancel').textContent='稍后记录';
   }
  }
 }
}
async function runMCP(key){
 if(toolBusy||busy||!Object.hasOwn(tools,key))return;
 toolBusy=true;mcpText='正在调用 '+key+'…';draw();const start=performance.now();
 try{
  const result=await timed(api.runDemoTool(key));
  mcpText=key+' · '+toolResult(key,result)+' · 请求往返 '+Math.round(performance.now()-start)+' ms';
 }catch{mcpText='工具未返回结果，请检查连接后重试。'}
 finally{toolBusy=false;draw()}
}
function readGreeting(){
 const speaker=$('#read-greeting'),note=$('#audio-state');
 if(!window.speechSynthesis){note.textContent='当前浏览器无法朗读，请使用屏幕按钮。';return}
 if(speaker.dataset.reading){note.textContent='';Xiaoan.stop();speaker.dataset.reading='';speaker.textContent='▶ 再听一次';return}
 Xiaoan.stop();const u=new SpeechSynthesisUtterance($('#greet-text').textContent);u.lang='zh-CN';u.rate=.88;
 speaker.dataset.reading='1';speaker.textContent='停止播放';note.textContent='正在朗读…';
 u.onend=u.onerror=e=>{speaker.dataset.reading='';speaker.textContent='▶ 再听一次';note.textContent=e.error&&!['canceled','interrupted'].includes(e.error)?'无法播放，请查看屏幕文字。':''};
 Xiaoan.play(u);
}
let revealActions=false;
function route(){
 present(false);if(current==='elder'){talk.disable();Xiaoan.stop()}
 disconnect();
 if(dialog.open)closeForm();notify("");current=Object.hasOwn(titles,location.hash.slice(1))?location.hash.slice(1):'home';
 main.dataset.view=current;setRoleLayout();document.title=$('h1').textContent=titles[current];
 document.querySelectorAll('nav button').forEach(b=>{const on=b.dataset.page===current;b.classList.toggle('selected',on);if(on)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')});
 revealActions=innerWidth<=700&&['elder','child'].includes(current);
 scrollTo(0,0);if(joined)connect();refresh();
}
document.addEventListener('click',e=>{const b=e.target.closest('[data-page]');if(b)location.hash=b.dataset.page;if(e.target.closest('[data-scroll]')){const box=$('[data-section=devices]');if(box){box.open=true;box.scrollIntoView({block:'start'})}}const tool=e.target.closest('[data-tool]');if(tool)runMCP(tool.dataset.tool);
 if(e.target.closest('[data-refresh]'))refresh();
 if(e.target.closest('#auto-talk')){Xiaoan.stop();talk.toggle()}
 if(e.target.closest('#read-greeting')){talk.stop();readGreeting()}else if(e.target.closest('#auto-talk'))talk.update(view);
 const control=e.target.closest("[data-op]");if(control&&!control.disabled)openOp(control)});
$('#refresh').onclick=refresh;
function present(on){
 document.body.classList.toggle('presenting',on);
 const b=$('#present');if(!b)return;
 b.textContent=on?'退出大屏':'大屏展示';b.setAttribute('aria-pressed',String(on));
 scrollTo(0,0);
}
if($('#present'))$('#present').onclick=()=>present(!document.body.classList.contains('presenting'));
window.addEventListener('keydown',e=>{if(e.key==='Escape'&&!document.querySelector('dialog[open]')&&document.body.classList.contains('presenting'))present(false)});

window.addEventListener('hashchange',route);
window.addEventListener('pagehide',()=>{stopMic();clearTimeout(poll);disconnect()});
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh()});
window.addEventListener('offline',()=>{talk.stop();if(cache.dashboard)cache.dashboard.error='网络离线';draw()});
window.addEventListener('online',refresh);
route();
