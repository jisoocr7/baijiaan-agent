// 业务状态由看板提供，语音事件只改变动作。
window.Xiaoan=(()=>{
 const states={
  ok:['日常守护','目前没有待处理提醒。设备信号只反映日常活动，不能代替本人确认。'],
  wait:['等待确认','请先听听本人怎么说。还没核实情况时，请保留提醒。'],
  urgent:['紧急提醒','请立即核实人员情况。有现实危险时，请直接联系当地紧急服务。'],
  family:['家人请跟进','请尽快联系本人。若没有接听，可请附近的亲友协助。收到协助请求后仍需核实结果。'],
  paused:['守护已暂停','可前往守护设置查看基础守护授权。已有提醒仍需处理。'],
  device:['设备需检查','设备离线、自检异常或记录不足。请检查设备供电和连接，再查看最新上报时间。'],
  lost:['连接待恢复','当前无法取得最新家庭状态。请检查网络并刷新，之前的提醒仍需核实。'],
  unknown:['状态待更新','暂时无法确认守护状态，请检查授权和设备记录。']
 };
 const colors={ok:'green',wait:'yellow',urgent:'red',family:'red'};
 function resolve({alert:a,failed,enabled,missing,escalated,confirmed,sampleOnly,interaction}){
  const active=a&&!a.resolved;
  const fault=active&&a.category==='device_fault';
  const unavailable=failed?'lost':enabled===false?'paused':missing||fault?'device':enabled!==true?'unknown':'';
  const risk=active&&!fault?(['sos','emergency'].includes(a.category)||a.status==='EMERGENCY_TRIGGERED'?'urgent':
    escalated||['NEIGHBOR_DISPATCHED','WAITING_CHILD_CONFIRM'].includes(a.status)?'family':a.level>=4?'urgent':'wait'):'';
  if(sampleOnly&&!unavailable&&!risk&&!confirmed)return {key:'sample',color:'gray',label:'暂无实测数据',tip:'当前只有预置设备样例。接入设备后可查看最近上报的活动信号。'};
  const key=risk||unavailable||'ok';
  const [label,tip]=confirmed&&key==='ok'?['已确认平安','本次问安已经核实。后续情况仍需结合新的家庭消息判断。']:states[key];
  return {interaction,key,color:colors[key]||'gray',label,tip,extra:risk&&unavailable?states[unavailable][0]:'',confirmed:key==='ok'&&confirmed};
 }
 let info=resolve({}),audio='',busy=false,utterance;
 const art='<span class="xa-stage" aria-hidden="true"><span class="xa-figure"></span><span class="xa-waves"><i></i><i></i><i></i></span></span>';
 const slot=(kind='main')=>'<button type="button" class="xa xa-'+kind+'" data-xa="'+kind+'" aria-haspopup="dialog">'+art+'<span class="xa-label"></span></button>';
 const guide=document.createElement('dialog');
 guide.className='xa-guide';guide.setAttribute('aria-labelledby','xa-title');
 guide.innerHTML='<form method="dialog"><button aria-label="关闭小安" class="dialog-close">×</button><div class="xa" data-xa="guide">'+art+'</div><strong>小安在，家安心</strong><h2 id="xa-title"></h2><p></p><button class="primary">知道了</button></form>';

 let opener;
 document.addEventListener('click',e=>{
  const button=e.target.closest('button[data-xa]');
  if(button){opener=button;document.body.append(guide);paint();guide.showModal()}
 });
 guide.addEventListener('close',()=>{guide.remove();if(opener?.isConnected)opener.focus({preventScroll:true})});
 function paint(){
  const {label,color,extra,confirmed,tip}=info;
  const action=audio||(busy||info.interaction==='thinking'?'思考中':'');
  const full=label+(extra?' · '+extra:'');
  document.querySelectorAll('[data-xa]').forEach(el=>{
   const kind=el.dataset.xa;
   const pose=info.interaction==='emergency'&&color==='red'?'alarm':action==='正在听'&&color!=='gray'?'listen':color==='gray'?'offline':color==='red'?'alarm':color==='yellow'?(info.interaction==='listening'?'listen':info.interaction==='greeting'?'wave':'concern'):confirmed?'thumb':
    action==='正在听'?'listen':action==='思考中'?'idle':kind==='elder'||kind==='week'||kind==='guide'?'wave':'idle';
   el.dataset.pose=pose;el.dataset.light=color;el.dataset.activity=action;
   // 演示家庭没有接入设备时用中性挥手形象，保留样例说明，不显示平安绿灯。
   if(info.key==='sample'&&kind==='elder'&&el.closest('main.rc7')){
    el.dataset.pose=action==='正在听'?'listen':'wave';
   }
   const tag=el.querySelector('.xa-label');
   if(tag){
    const title=kind==='week'?'小安 · 此刻'+label:'小安 · '+label;
    tag.textContent=title+(extra?' · '+extra:'')+(action&&kind==='elder'?' · '+action:'');
    el.setAttribute('aria-label','小安，'+full+'，查看说明');
    el.title='小安 · '+full+'，点击了解详情';
   }
  });
  guide.querySelector('h2').textContent=full;
  guide.querySelector('p').textContent=tip+(extra?' '+extra+'，暂时无法确认最新情况。':'');
 }
 function set(input,working=false){info=resolve(input);busy=working;paint()}
 function mic(on){utterance=null;audio=on?'正在听':'';paint()}
 function play(u){
  utterance=u;
  u.addEventListener('start',()=>{if(utterance===u){audio='正在说';paint()}});
  const end=()=>{if(utterance===u)mic(false)};
  u.addEventListener('end',end);u.addEventListener('error',end);
  speechSynthesis.speak(u);
 }
 function stop(){if(utterance)mic(false);window.speechSynthesis?.cancel()}
 return {slot,set,resolve,play,stop,mic,paint};
})();
