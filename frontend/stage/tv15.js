// Display only. No step submission, microphone, sound or writes to family state.
(() => {
 const el = id => document.getElementById(id);
 let state, online = false, lastView, lastEvent, controls;
 function set(id,value) {
   if(el(id).textContent!==value) el(id).textContent=value;
 }
 function display(now,period){
   const daily = ['wave',({morning:'早上好',noon:'下午好',night:'晚上好'})[period]+'，王奶奶','小安在这儿陪您。','daily'];
   if(!state) return online?daily:['concern','正在连接小安',''];
   const {steps, signals, resolved, level, status}=state;
   const ids=steps.map(s=>s.id), last=ids[ids.length-1];
   if(!online) return ['concern','连接暂时中断','正在重新连接'];
   if(last==='speakerFault15')return ['concern','这次问安暂停了','小安稍后再来。'];
   if(!resolved&&ids.includes('scene-fault')&&level<4)
     return ['concern','设备需要检查','这次问安已暂停。'];
   if(!resolved&&level){
     const hazard={'scene-gas':'燃气','scene-co':'一氧化碳','scene-smoke':'烟雾'};
     const urgent=ids.slice().reverse().find(id=>hazard[id]||id==='help'||id==='danger');
     if(hazard[urgent]) return ['alarm',hazard[urgent]+'报警演练','请立即到安全处求助。'];
     if(last==='arrive')return ['listen','亲友到门口了','请先核对来人身份。'];
     if(last==='accept')return ['wave','亲友正赶过来','有人回应了您的求助。'];
     if(urgent||status==='ESCALATED_AFTER_DISTRESS_REPLY')
       return ['alarm','收到您的求助了','子女端已显示提醒。'];
     if(ids.some(id=>['scene-suspicious','scene-scam','voiceCall','voicePay'].includes(id)))
       return ['concern','先别转钱','和家人核实一下。'];
     if(status==='WAITING_ELDER_REPLY'){
       if(state.speech){
         const lines={
           prepare:['wave','王奶奶，您好呀','小安来问个好。'],
           listen:['listen','小安在听','您直接说就好。'],
           decode:['listen','小安听到了','请稍等一下。'],
           silent:['concern','您还好吗？','还没听到您的回答。'],
           unclear:['concern','没听清您的回答','还没有确认平安。']
         };
         if(lines[signals.voice])return lines[signals.voice];
       }
       const henan=state.speech||localStorage.accent13!=='mandarin';
       return ['listen',henan?'王奶奶，今儿个过得咋样呀？':'王奶奶，今天睡得怎么样？',henan?'俺是小安。':'我是小安。'];
     }
     if(status==='WAITING_PHONE_CONFIRM')return ['listen','您还好吗？','正在模拟电话确认。'];
     if(last==='invite')return ['concern','已请亲友帮忙','正在等对方回应。'];
     return ['concern','家人端有提醒','等家人和您联系。'];
   }
   if(now-signals.arrived>=0&&now-signals.arrived<10000)
     return ['wave','回来啦？','快坐这儿歇歇脚。'];
   if(resolved&&now-lastEvent<14000){
     if(['reply','safe'].includes(last))return ['thumb','您没事就好','小安收到啦。'];
     return ['thumb','这次提醒已处理',''];
   }
   return daily;
 }
 function render(){
   const date=new Date(), h=date.getHours();
   const period=h<6||h>=18?'night':h<12?'morning':'noon';
   document.body.dataset.period=period;
   set('date',(date.getMonth()+1)+'月'+date.getDate()+'日　星期'+'日一二三四五六'[date.getDay()]);
   set('clock',String(h).padStart(2,'0')+':'+String(date.getMinutes()).padStart(2,'0'));
   const [pose,line,hint,mode='focus']=display(+date,period);
   document.body.dataset.pose=pose;
   document.body.dataset.mode=mode;
   set('line',line);set('hint',hint);
   const notice=state?.signals.board==='设备待检查'?'感应设备需要检查':'';
   const msg=!online&&state?'正在重连':notice;
   set('notice',msg);el('notice').hidden=!msg;
 }
 async function subscribe(){
   for(;;){
     const ctrl=new AbortController(), timer=setTimeout(()=>ctrl.abort(),22000);
     try{
       const query=online?'?seq='+state.seq+'&run='+encodeURIComponent(state.run):'';
       const r=await fetch('/link/state'+query,{signal:ctrl.signal,cache:'no-store'});
       if(!r.ok)throw Error();
       const data=await r.json();
       if(!data.signals||!Array.isArray(data.steps))throw Error();
       const view=data.run+'-'+data.rev;
       if(view!==lastView){lastEvent=lastView?Date.now():0;lastView=view}
       state=data;online=true;render();
     }catch{
       online=false;render();
       await new Promise(done=>setTimeout(done,1500));
     }finally{clearTimeout(timer)}
   }
 }
 function showControls(){
   document.body.classList.add('controls');clearTimeout(controls);
   controls=setTimeout(()=>document.body.classList.remove('controls'),3200);
 }
 const full=el('full');
 full.hidden=!document.fullscreenEnabled;
 full.onclick=async()=>{
   try{
     if(document.fullscreenElement)await document.exitFullscreen();
     else await document.documentElement.requestFullscreen();
     full.blur();
   }catch{set('full','请用浏览器全屏')}
 };
 document.addEventListener('fullscreenchange',()=>set('full',document.fullscreenElement?'退出全屏':'全屏显示'));
 for(const type of ['pointerdown','pointermove','keydown'])document.addEventListener(type,showControls);
 document.addEventListener('visibilitychange',render);
 render();setInterval(render,1000);subscribe();
})();
