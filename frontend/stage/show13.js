(() => {
 const $=q=>document.querySelector(q);
 const key='baijiaan.rc15.local.wang.v83';
 const frames=Object.fromEntries([...document.querySelectorAll('iframe')].map(f=>[f.name,f]));
 const buttons=[...document.querySelectorAll('button[data-target]')];
 const small=matchMedia('(max-width:949px)');
 const names={li:'李阿姨',zhang:'张叔叔',chen:'陈女士',wang:'王小梅'};
 let packet=null,lastAlert=0,connected=false;
 let focus='elder',ready=false,busy=false,lastContact='',lastStep='';
 const get=()=>{try{return JSON.parse(localStorage.getItem(key))}catch{return null}};
 function select(next){
   if(!frames[next])return;
   focus=next;
   buttons.forEach(b=>{
     const active=b.dataset.target===focus;
     b.setAttribute('aria-pressed',String(active));
     frames[b.dataset.target].closest('section').classList.toggle('active',active);
   });
   requestAnimationFrame(fit);
 }
 function fit(){
   frames.elder.contentWindow.Demo13?.visible(!small.matches||focus==='elder');
   for(const frame of Object.values(frames)){
     const {clientWidth:w,clientHeight:h}=frame.parentElement;
     if(!w||!h)continue;
     const scale=small.matches?Math.min(1,h/504):Math.min(1,w/330,h/606);
     frame.style.width=Math.ceil(w/scale)+'px';
     frame.style.height=Math.ceil(h/scale)+'px';
     frame.style.transform='scale('+scale+')';
   }
 }
 function displayContact(id){
   if(!Object.hasOwn(names,id))return;
   const win=frames.neighbor.contentWindow;
   if(win.location.hash!=='#neighbor/'+id)win.location.replace('rc8.html?stage=1#neighbor/'+id);
   $('#who').textContent=names[id];
 }
 function show(s){
   if(!s)return;
   const id=Object.hasOwn(names,s.contact)?s.contact:'li';
   if(lastContact!==id||s.rev!==lastStep){
     displayContact(id);lastContact=id;
   }
   const done=s.phase==='done',asking=['ask','phone15'].includes(s.phase),active=!(done||s.phase==='daily');
   const visit=s.visit,peer=names[id];
   const working=['requested','accepted','arrived'].includes(visit);
   const caption=done?(s.outcome==='safe'?'已确认平安':'本次提醒已处理'):
     s.urgent?(Care14.alarm(s)?Care14.alarm(s)+'报警，请家人核实':s.phase==='notified'?'已提醒家人，等待回应':'紧急提醒，家人跟进中'):
     s.phase==='phone15'?'模拟电话确认，等待本人回应':
     s.community15&&s.visit==='none'&&!s.answer?'仍未回应，请家人安排协助':
     asking?'小安已问候，等待本人回应':
     s.phase==='daily'?'日常守护':s.phase==='fault'?'设备待检查':
     Care14.risk(s)?(s.scene==='suspicious'?'可疑来电':'转账风险')+(s.answer?'，已联系本人':'，等待家人核实'):
     s.answer?'家人已联系上王奶奶':
     ({requested:'等待'+peer+'回应',accepted:peer+'已答应上门',arrived:peer+'已到达门口',declined:peer+'暂时不方便',
       door:'敲门未回应，等待家人跟进',well:'已见到本人，等待家人确认',contact:'请家人进一步联系'})[visit]||'已提醒家人核实';
   document.body.dataset.alert=String(!!s.urgent&&!done);
   const sensor=packet?.signals;
   const recent=sensor?.arrived&&Date.now()-sensor.arrived<12000;
   $('#now').textContent=s.phase==='daily'&&packet?.hardware?(packet.armed?'正在观察雷达活动':recent?'已检测到开门、关门和有人，欢迎回家':sensor.board==='设备待检查'?'雷达信号中断，请检查设备':[sensor.door,sensor.radar].filter(Boolean).join(' · ')||caption):caption;
   $('#time').textContent=s.trail.at(-1)?.[0]||'';
   if(s.phase==='daily'&&packet?.hardware&&packet.room&&sensor.board==='C3 在线'){
     const watch=packet.room;
     if(!watch.enabled)$('#now').textContent='自动问安已暂停';
     else if(packet.armed)$('#now').textContent='有人，已连续 '+watch.seconds+' 秒少动';
     else if(!recent)$('#now').textContent=watch.reason;
   }
   if(s.phase==='daily'&&packet?.speech&&sensor.speaker_online===false)$('#now').textContent='音箱未响应，请检查连接';
   if(packet?.speech&&(s.phase==='ask'||s.speakerFault||(!active&&sensor.voice==='prepare')))$('#now').textContent=sensor.speaker;
   $('#time').hidden=s.phase==='daily';
   $('#mode').textContent=connected?(packet?.hardware&&s.phase==='daily'?packet.signals.board:packet?.source||'本机联调'):'连接中';
   $('#start span').textContent=asking?'等待回应':'晨间问安';
   $('#start').dataset.wait=String(asking);
   $('#start').disabled=!ready||!connected||busy||active||packet?.armed;
   $('#more14').disabled=!ready||!connected||busy||active;
   if(active&&$('#scenes14').open)$('#scenes14').close();
   $('#reset').disabled=!ready||!connected||busy||s.phase==='daily'&&!packet?.armed;
   const step=s.rev;
   if(lastStep!==step){
     lastStep=step;
     select(s.phase==='daily'||asking||done||Care14.risk(s)&&!s.urgent&&s.trail.length===1?'elder':working?'neighbor':'child');
   }
 }
 async function act(action){
   const api=frames.elder.contentWindow.Demo13;
   if(!api||!ready||busy)return;
   busy=true;show(get());
   try{
     if(action!=='timeout'){
       if(frames.child.contentWindow.location.hash!=='#child')frames.child.contentWindow.location.replace('rc8.html?stage=1#child');
       select('elder');
     }
     await api.run(action);
     Object.values(frames).forEach(f=>f.contentWindow.scrollTo(0,0));
   }finally{busy=false;show(get())}
 }
 $('#start').onclick=()=>act('remote11');
 function details(){
   const d=packet;if(!d)return;
   const signals=d.signals;
   $('#source15').textContent=d.source;
   const summary=d.resolved?'已结案':d.level?('L'+d.level+' · '+({1:'问候本人',2:'模拟电话确认',3:'提醒子女核实',4:d.status==='ESCALATED_TO_COMMUNITY'?'升级至社区协助演练':d.status==='NEIGHBOR_VISIT_REQUESTED'?'邻里协助':'紧急跟进'})[d.level]):'等待守护事件';
   $('#progress15').textContent=summary;
   const items=[['后端',connected?'本机已连接':'正在重连']];
   if(signals.plug)items.push(['插座回放',signals.plug]);
   if(d.hardware)items.push(['门磁与雷达',[signals.board,signals.door,signals.radar].filter(Boolean).join(' · ')]);
   items.push(['问安语音',signals.speaker_online===false?'音箱未响应':signals.speaker]);
   if(d.speech&&signals.speaker_seen)items.push(['上次握手',signals.speaker_seen]);
   if(d.hardware&&d.room){
     items.push(['自动问安',d.room.enabled?(d.room.quick?'单次演练 · 30 秒':'日间观察 · 20 分钟'):'已暂停']);
     if(signals.proof)items.push(['触发依据',signals.proof]);
     else if(d.room.enabled)items.push(['观察进度',d.armed?d.room.seconds+' 秒 · '+d.room.frames+' 次确认有人':d.room.reason]);
   }
   if(d.hardware){
     items.push(['最近采样',signals.last?signals.last+' · 能量 '+signals.energy:'等待数据'],['后端已接收',signals.accepted+' 条采集事件']);
     if(signals.events.length)items.push(['最新动态',signals.events.slice(0,4).join('\n')]);
   }
   if(d.case)items.push(['事件编号',d.case]);
   $('#devices15').replaceChildren(...items.flatMap(([k,v])=>{const a=document.createElement('dt'),b=document.createElement('dd');a.textContent=k;b.textContent=v;return [a,b]}));
   $('#tip15').textContent=signals.notice||'静默联调。电话与社区转派为模拟，消息不会发到外部。';
   $('#arm15').hidden=!d.hardware||!d.room||d.level>0&&!d.resolved;
   $('#arm15').disabled=!connected||busy;
   $('#arm15').textContent=d.room?.enabled?'暂停自动问安':d.room?.quick?'再观察一次':'开启自动问安';
 }
 function tick15(){
   if(!connected||!packet?.deadline||packet.resolved)return;
   const seconds=Math.max(0,Math.ceil(packet.deadline-Date.now()/1000));
   if(packet.level<=2)$('#start span').textContent=(packet.level===1?'问安 ':'电话 ')+seconds+' 秒';
 }
 setInterval(tick15,500);
 $('#info15').onclick=()=>{details();$('#details15').showModal()};
 $('#arm15').onclick=()=>{$('#details15').close();act(packet?.room?.enabled?'pause15':'arm15')};
 window.addEventListener('message',e=>{
   if(e.origin!==location.origin||!Object.values(frames).some(f=>f.contentWindow===e.source))return;
   if(e.data?.topic==='alert15'){
     const note=e.data.note;
     if(note.includes('连接中断')){connected=false;show(get());$('#now').textContent='连接中断，请检查本机服务'}
     const el=$('#alert15');el.textContent=note;el.hidden=false;clearTimeout(lastAlert);
     lastAlert=setTimeout(()=>el.hidden=true,4400);
   }
   if(e.data?.topic==='link15'){
     const data=e.data.data;
     if(packet?.run===data.run&&packet.seq>data.seq)return;
     packet=data;connected=true;show(get());details();tick15();
   }
 });
 $('#speech').onclick=()=>{
   select('elder');
   fit();
   frames.elder.contentWindow.Demo13?.voice?.();
 };
 const menu=$('#scenes14');
 $('#more14').onclick=()=>menu.showModal();
 menu.onclick=e=>{
   const choice=e.target.closest('[data-run]');
   if(!choice)return;
   menu.close();act(choice.dataset.run);
 };
 const confirm=$('dialog[aria-labelledby=confirm]');
 $('#reset').onclick=()=>{
   if(get()?.phase==='done')return act('scene-daily');
   confirm.returnValue='cancel';confirm.showModal();
 };
 confirm.onclose=()=>{if(confirm.returnValue==='yes')act('scene-daily')};
 $('#expand').hidden=!document.fullscreenEnabled;
 $('#expand').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();
 document.addEventListener('fullscreenchange',()=>{
   const title=document.fullscreenElement?'退出全屏':'进入全屏';
   $('#expand').title=title;$('#expand').setAttribute('aria-label',title);
 });
 buttons.forEach((button,i)=>{
   button.onclick=()=>select(button.dataset.target);
   button.onkeydown=e=>{
     if(!['ArrowLeft','ArrowRight'].includes(e.key))return;
     e.preventDefault();
     const other=buttons[(i+(e.key==='ArrowLeft'?2:1))%3];
     other.focus();other.click();
   };
 });
 function init(){
   ready=!!frames.elder.contentWindow.Demo13;
   frames.child.contentDocument.addEventListener('click',e=>{
     const peer=e.target.closest('[data-phone13]')?.dataset.phone13;
     if(peer)displayContact(peer);
   },true);
   frames.child.contentWindow.addEventListener('hashchange',()=>{
     const peer=frames.child.contentWindow.location.hash.split('/')[1];
     displayContact(peer||get()?.contact||'li');
   });
   frames.neighbor.contentWindow.addEventListener('hashchange',()=>{
     const peer=frames.neighbor.contentWindow.location.hash.split('/')[1];
     if(Object.hasOwn(names,peer))$('#who').textContent=names[peer];
   });
   for(const button of buttons){
     const role=button.dataset.target,call=frames[role].contentDocument.getElementById('call13');
     if(!call)continue;
     new MutationObserver(()=>{
       const ring=call.open&&call.dataset.phase==='incoming';
       button.dataset.ring=String(ring);
       if(ring&&small.matches)select(role);
     }).observe(call,{attributes:true,attributeFilter:['open','data-phase']});
   }
   fit();show(get());
   if(!ready)$('#now').textContent='未能连接，请刷新页面';
 }
 window.addEventListener('storage',e=>{if(e.key===key)show(get())});
 window.addEventListener('pageshow',()=>{fit();show(get())});
 window.addEventListener('load',init,{once:true});
 window.addEventListener('resize',fit);
 select('elder');fit();
})();
