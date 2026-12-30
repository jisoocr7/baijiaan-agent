// 业务状态由看板提供，语音事件只改变动作。
window.Xiaoan=(()=>{
 const states={
  ok:['日常守护','家里暂未发现异常。想知道家人过得怎么样，可以打个电话聊聊。'],
  wait:['等待确认','先听听家人怎么说。还没问清楚前，请保留提醒。'],
  urgent:['紧急提醒','请立即核实人员情况。有现实危险时，请直接联系当地紧急服务。'],
  family:['家人请跟进','请尽快给家人打电话。没人接时，可以请附近的亲友上门看看。'],
  paused:['守护已暂停','可在「守护设置」里重新开启。别忘了看看之前的提醒。'],
  device:['设备需检查','请检查设备电源和网络，再看看最近一次更新时间。'],
  lost:['连接待恢复','暂时看不到家里的最新情况。请检查网络后刷新，别忘了之前的提醒。'],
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
  if(button&&!button.closest(".elder-friend")){opener=button;document.body.append(guide);paint();guide.showModal()}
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
   const tag=el.querySelector('.xa-label');
   if(tag){
    const title=kind==='week'?'小安 · 此刻'+label:'小安 · '+label;
    tag.textContent=title+(extra?' · '+extra:'')+(action&&kind==='elder'?' · '+action:'');
    el.setAttribute('aria-label','小安，'+full+'，查看说明');
    el.title='小安 · '+full+'，点击了解详情';
    if(el.closest('.elder-friend')){el.removeAttribute('aria-haspopup');el.title='点小安，再听一遍';el.setAttribute('aria-label','小安，'+full+'，再听一遍')}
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
