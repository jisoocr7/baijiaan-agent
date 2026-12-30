// 两个同源页面之间的临时通话。绝不拨出电话，也不代替双方更新守护事件。
window.Call13=(()=>{
 const $=s=>document.querySelector(s);
 const icon='<svg viewBox="0 0 24 24" width="19" height="19" stroke="currentColor" fill="none" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M6 3H3c-1 9 9 19 18 18v-5l-5-2-2 2a18 18 0 0 1-6-6l2-2-2-5Z"/></svg>';
 const button=(id,who,label='电话')=>'<button type="button" data-phone13="'+id+'" aria-label="打给'+who+'">'+icon+label+'</button>';
 const role=()=>{
   const [r,id]=location.hash.slice(1).split('/');
   if(r==='neighbor')return People83.valid(id)?id:'li';
   if(r==='child'||r==='elder')return r;
   return '';
 };
 const title=(id,me)=>id==='child'?(me==='elder'?'孩子':'王奶奶的家人'):id==='elder'?'妈妈':People83.name(id);
 const valid=(a,b)=>a==='child'&&('elder'===b||People83.valid(b))||b==='child'&&('elder'===a||People83.valid(a));
 const uid=()=>crypto.randomUUID?.()||Date.now()+'-'+Math.random();
 const win=uid();
 const channel='BroadcastChannel' in window?new BroadcastChannel('bja.local.call13'):null;
 const sheet=document.createElement('dialog');
 sheet.id='call13';sheet.setAttribute('aria-labelledby','peer13');
 sheet.innerHTML='<div class="badge13">本机语音 · 不拨出电话</div><div class="contact13" aria-hidden="true"></div><h2 id="peer13"></h2><p id="phoneState13" role="status"></p><audio autoplay playsinline></audio><div class="options13"></div>';
 document.body.append(sheet);
 const audio=sheet.querySelector('audio'),options=$('#call13 .options13'),state=$('#phoneState13');
 const sos=document.createElement('button');
 sos.id='callSOS13';sos.type='button';sos.textContent='求助';sos.hidden=true;
 sos.onclick=()=>$('.elder [data-act=help]')?.click();
 sheet.append(sos);
 let alertText='';
 function showAlert(){
   const elder=call?.me==='elder';
   const badge=sheet.querySelector('.badge13');
   badge.textContent=alertText||'本机语音 · 不拨出电话';
   badge.classList.toggle('alert13',!!alertText);
   badge.setAttribute('role',alertText?'alert':'note');
   sos.hidden=!elder;
   if(!elder)return;
   sos.disabled=!$('.elder [data-act=help]');
   sos.textContent=sos.disabled?'家人端已有紧急提醒':'求助';
 }
 let call=null;
 function signal(c,kind,data){
   channel?.postMessage({kind,data,session:c.id,from:c.me,to:c.peer,src:win,target:c.target});
 }
 function view(c,phase,text,actions){
   if(call!==c)return;
   c.phase=phase;
   sheet.dataset.phase=phase;
   state.textContent=text;
   options.innerHTML=actions.map(([action,label])=>'<button type="button" data-op="'+action+'">'+label+'</button>').join('');
   showAlert();
   if(!sheet.open){sheet.showModal();if(phase==='incoming')options.querySelector('[data-op=answer]').focus()}
 }
 const hang=['end','挂断'],back=['end','返回'];
 function quiet(c){
   clearInterval(c.ringTimer);
   c.context?.close().catch(()=>{});c.context=null;
 }
 function ring(c){
   // One soft notification pulse when the browser permits foreground sound.
   try{
     const ctx=c.context=new AudioContext();
     const pulse=()=>{
       if(ctx.state!=='running'||call!==c||c.phase!=='incoming')return;
       const tone=ctx.createOscillator(),gain=ctx.createGain(),now=ctx.currentTime;
       tone.frequency.value=620;
       gain.gain.setValueAtTime(0,now);gain.gain.linearRampToValueAtTime(.08,now+.04);
       gain.gain.exponentialRampToValueAtTime(.0001,now+.52);
       tone.connect(gain).connect(ctx.destination);tone.start();tone.stop(now+.57);
     };
     ctx.resume().then(pulse).catch(()=>{});
     c.ringTimer=setInterval(pulse,3100);
   }catch{}
 }
 function stop(c){
   quiet(c);
   clearTimeout(c.timer);clearInterval(c.clock);
   c.pc?.close();c.pc=null;
   c.stream?.getTracks().forEach(t=>t.stop());c.stream=null;
   audio.pause();audio.srcObject=null;
 }
 function end(note='',notify=true){
   const c=call;if(!c)return;
   if(notify&&c.phase!=='over'&&c.phase!=='demo')signal(c,'end',note);
   stop(c);
   if(note){
     const offline=note==='对方窗口未打开';
     const demo=offline||note.includes('麦克风')||note.includes('浏览器');
     view(c,'over',note,[
       ...(offline?[['open','打开对方窗口']]:[]),
       ['retry','重拨'],...(demo?[['demo','模拟通话']]:[]),back]);
   }else{
     call=null;sheet.close();
     if(c.me==='elder')Talk84.resume?.();
   }
 }
 function start(me,peer,id,target){
   Family84.pausePlayback?.();
   if(me==='elder'){
     Talk84.closeForCall?.();
     // The text draft stays in the current page. A reading pane must never block a callback.
     $('#inbox84')?.close();$('#family11')?.close();
   }
   const c=call={id,me,peer,target,caller:!target,candidates:[]};
   $('#peer13').textContent=title(peer,me);
   $('#call13 .contact13').textContent=peer==='child'?'家':title(peer,me)[0];
   return c;
 }
 function timeout(c,ms,note){
   clearTimeout(c.timer);c.timer=setTimeout(()=>{if(call===c)end(note)},ms);
 }
 function dial(peer){
   const me=role();
   if(!valid(me,peer)||call)return;
   const c=start(me,peer,uid(),null);
   view(c,'search','正在呼叫…',[hang]);
   if(!channel)return end('此浏览器不支持本机语音',false);
   signal(c,'find');
   timeout(c,1500,'对方窗口未打开');
 }
 function connected(c){
   if(call!==c||c.phase!=='connecting'||!audio.srcObject?.active||c.pc?.connectionState!=='connected')return;
   clearTimeout(c.timer);
   view(c,'connected','语音已接通 · 00:00',[['mute','静音'],hang]);
   const start=Date.now();
   c.clock=setInterval(()=>{
     const s=Math.floor((Date.now()-start)/1000);
     state.textContent='通话中 · '+[Math.floor(s/60),s%60].map(i=>String(i).padStart(2,'0')).join(':');
   },1000);
 }
 function isLive(c){return call===c&&['connecting','connected'].includes(c.phase)}
 async function setup(c){
   view(c,'connecting','双方允许麦克风后即可通话',[hang]);
   timeout(c,30000,'麦克风或语音连接超时');
   if(!window.RTCPeerConnection||!navigator.mediaDevices?.getUserMedia)return end('此浏览器不支持本机语音');
   try{
     const stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true},video:false});
     if(!isLive(c)){stream.getTracks().forEach(t=>t.stop());return}
     c.stream=stream;
     const pc=c.pc=new RTCPeerConnection({iceServers:[]});
     for(const track of stream.getAudioTracks()){
       pc.addTrack(track,stream);
       track.onended=()=>{if(isLive(c))end('麦克风已断开')};
     }
     pc.onicecandidate=e=>{if(e.candidate&&isLive(c))signal(c,'ice',e.candidate.toJSON())};
     pc.ontrack=e=>{
       if(!isLive(c))return;
       audio.srcObject=new MediaStream([e.track]);
       audio.play().catch(()=>{
         if(!isLive(c))return;
         if(!options.querySelector('[data-op=play]'))options.insertAdjacentHTML('afterbegin','<button data-op="play">点此播放声音</button>');
       });
       connected(c);
     };
     pc.onconnectionstatechange=()=>{
       if(!isLive(c))return;
       if(['disconnected','closed','failed'].includes(pc.connectionState))end('语音连接中断');
       else connected(c);
     };
     if(c.caller)await offer(c);
     else signal(c,'ready');
   }catch{if(isLive(c))end('麦克风不可用，请检查授权')}
 }
 async function offer(c){
   if(!c.pc||!c.ready||c.offered)return;
   c.offered=true;
   await c.pc.setLocalDescription(await c.pc.createOffer());
   if(isLive(c))signal(c,'description',c.pc.localDescription.toJSON());
 }
 async function receive({data:m}){
   const me=role();
   if(!m||m.to!==me||!valid(m.from,me)||(m.target&&m.target!==win))return;
   if(m.kind==='find'){
     const busy=!!(call&&call.phase!=='over')||!!document.querySelector('#voice84[open]');
     const dest={id:m.session,me,peer:m.from,target:m.src};
     const send=()=>{if(role()===me)signal(dest,busy?'busy':'available')};
     if(document.hidden||busy)setTimeout(send,100);else send();
     return;
   }
   if(m.kind==='ring'){
     if(call?.phase==='over')end('',false);
     if($('#voice84[open]'))return signal({id:m.session,me,peer:m.from,target:m.src},'busy');
     if(call)return signal({id:m.session,me,peer:m.from,target:m.src},'busy');
     const c=start(me,m.from,m.session,m.src);
     view(c,'incoming','邀请您语音通话',[['decline','拒接'],['answer','接听']]);
     ring(c);signal(c,'ringing');timeout(c,32000,'来电未接听');
     return;
   }
   const c=call;
   if(!c||c.id!==m.session||c.peer!==m.from||c.target&&m.src!==c.target||c.phase==='over')return;
   if(m.kind==='busy')return end('对方正忙，请稍后再试',false);
   if(m.kind==='available'&&c.phase==='search'){
     c.target=m.src;
     view(c,'dialing','正在呼叫…',[hang]);signal(c,'ring');timeout(c,30000,'无人接听');
   }
   if(m.kind==='ringing'&&c.phase==='dialing')state.textContent='等待对方接听…';
   if(m.kind==='end')return end(m.data||'对方已挂断',false);
   if(m.kind==='answer'&&c.phase==='dialing')return setup(c);
   if(!isLive(c))return;
   try{
     if(m.kind==='ready'&&c.caller){c.ready=true;await offer(c)}
     if(m.kind==='ice'){
       if(c.pc?.remoteDescription)await c.pc.addIceCandidate(m.data);
       else c.candidates.push(m.data);
     }
     if(m.kind==='description'){
       await c.pc.setRemoteDescription(m.data);
       for(const ice of c.candidates.splice(0))await c.pc.addIceCandidate(ice);
       if(!c.caller){
         await c.pc.setLocalDescription(await c.pc.createAnswer());
         if(isLive(c))signal(c,'description',c.pc.localDescription.toJSON());
       }
     }
   }catch{if(isLive(c))end('语音连接失败')}
 }
 if(channel)channel.onmessage=receive;
 sheet.oncancel=e=>{e.preventDefault();end()};
 options.onclick=e=>{
   const c=call;if(!c)return;
   switch(e.target.dataset.op){
     case 'end':end();break;
     case 'decline':signal(c,'end','对方未接听');end('',false);break;
     case 'answer':quiet(c);signal(c,'answer');setup(c);break;
     case 'mute':{
       const tr=c.stream?.getAudioTracks()[0];if(!tr)break;
       tr.enabled=!tr.enabled;e.target.textContent=tr.enabled?'静音':'取消静音';break;
     }
     case 'play':audio.play().then(()=>e.target.remove()).catch(()=>end('声音无法播放'));break;
     case 'demo':view(c,'demo','模拟通话中 · 未连接对方',[hang]);break;
     case 'open':{
       const path=People83.valid(c.peer)?'neighbor/'+c.peer:c.peer;
       window.open(location.pathname+'#'+path,'_blank','noopener');
       state.textContent='对方页面打开后，请点重拨';break;
     }
     case 'retry':end('',false);dial(c.peer);break;
   }
 };
 document.addEventListener('click',e=>{
   const b=e.target.closest('[data-phone13]');if(b)dial(b.dataset.phone13);
 });
 window.addEventListener('hashchange',()=>{if(call&&role()!==call.me)end()});
 window.addEventListener('pagehide',()=>end());
 function mount(r,s){
   if(call&&role()!==call.me)end();
   alertText='';
   if(s.urgent&&s.phase!=='done'){
     if(r==='elder'&&Care14.alarm(s))alertText=$('.elder h1')?.textContent||'一氧化碳报警';
     if(r==='child')alertText=Care14.alarm(s)?Care14.alarm(s)+'报警 · 请立即核实':'收到紧急提醒 · 请立即核实';
   }
   if(call&&r==='elder')Talk84.pause?.();
   if(call)showAlert();
   if(r==='child'&&$('#view8.chatting82')){
     const heading=$('.room82 .bar82 .who83');
     if(heading)heading.lastChild.textContent=People83.name(People83.selected(s))+' ▾';
   }
   if(r==='neighbor'){
     const anchor=$('#view8 .neighbor .buttons8');
     if(anchor)anchor.insertAdjacentHTML('beforeend',button('child','王奶奶的家人','打给家人'));
   }
   if(r==='child'&&$('#view8.home84')&&Room82.active(s)){
     const peer=People83.current(s),controls=$('#view8 .child .buttons8');
     const label='打给'+People83.name(peer);
     if(controls)controls.insertAdjacentHTML('afterbegin',button(peer,People83.name(peer),label));
     else $('.actions84')?.insertAdjacentHTML('beforeend',button(peer,People83.name(peer),label));
   }
 }
 return {mount,button,family:()=>dial(role()==='elder'?'child':'elder')};
})();
