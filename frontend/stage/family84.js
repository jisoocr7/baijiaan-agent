// 亲情留言独立存储，守护联系人和协助时间线不读写此库。
const Family84=(()=>{
 const $=q=>document.querySelector(q);
 const esc=t=>String(t).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
 const time=t=>new Date(t).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'});
 const paths={
 phone:'M6 3H3c-1 9 9 19 18 18v-5l-5-2-2 2a18 18 0 0 1-6-6l2-2-2-5Z',
 mic:'M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0ZM5 10v1a7 7 0 0 0 14 0v-1M12 18v4M9 22h6',
 chat:'M21 11a9 8 0 0 1-12 7.6L4 21l1.5-5A9 8 0 1 1 21 11ZM8 10h8M8 14h5',
 clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2',
 people:'M15 21v-2a6 5 0 0 0-12 0v2M12 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0M16 4a3 3 0 0 1 0 6M17 14q5 1 5 7'
 };
 const icon=k=>`<svg aria-hidden="true" viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`;
 const dialog=$('#voice84'),drafts={};
 const member='孩子';
 let db,who='',rows=[],serial=0,stream,rec,interval,clip,waitingForMic=false,recordToken=0,sound,url,automatic=false,urgent=false,speaking=0;
 const signal='bja.family13.changed',readKey=()=>signal+'.seen.'+who;
 function store(op,value){
  if(!db)db=new Promise((resolve,reject)=>{
   const open=indexedDB.open('baijiaan.rc15.family',1);
   open.onupgradeneeded=()=>open.result.createObjectStore('letters',{keyPath:'id',autoIncrement:true});
   open.onsuccess=()=>resolve(open.result);open.onerror=()=>reject(open.error);
  });
  return db.then(d=>new Promise((resolve,reject)=>{
   const tx=d.transaction('letters',op==='getAll'?'readonly':'readwrite'),table=tx.objectStore('letters');
   const req=op==='add'?table.add(value):table[op]();
   tx.oncomplete=()=>resolve(req.result);tx.onabort=()=>reject(tx.error);
  }));
 }
 const note=t=>{if($('#note84'))$('#note84').textContent=t};
 function stop(){
  speaking++;Xiaoan.stop();
  if(sound){sound.pause();sound=null}
  if(url){URL.revokeObjectURL(url);url=null}
  document.querySelectorAll('.playing84').forEach(b=>{b.classList.remove('playing84');b.textContent=b.dataset.original});
 }
 function play(m,b,auto=false){
  const pause=b?.classList.contains('playing84');
  stop();if(pause)return;
  const token=speaking;
  const fail=()=>{if(token===speaking){stop();note('暂时无法播放，请点一下再听。')}};
  const end=()=>{if(token===speaking)stop()};
  if(b){b.dataset.original=b.textContent;b.textContent='停止播放';b.classList.add('playing84')}
  if(m.blob){
   url=URL.createObjectURL(m.blob);sound=new Audio(url);sound.onended=end;sound.onerror=fail;sound.play().catch(fail);
  }else if('speechSynthesis' in window){
   const u=new SpeechSynthesisUtterance((auto?'王奶奶，'+member+'给您留言了。':'')+m.text);
   u.lang='zh-CN';u.rate=.9;
   const voice=speechSynthesis.getVoices().find(v=>v.localService&&/^zh/i.test(v.lang));if(voice)u.voice=voice;
   u.onend=end;u.onerror=fail;Xiaoan.play(u);
  }else fail();
 }
 function bubble(m){
  const mine=m.from===who;
  return `<div class="letter84 ${mine?'mine84':''}"><small>${mine?'我':who==='elder'?member:'妈妈'} · ${time(m.at)}</small><div>${m.blob?'':esc(m.text)}${m.blob||!mine?`<button data-hear="${m.id}">▶ ${m.blob?'语音 '+m.seconds+' 秒':'听留言'}</button>`:''}</div></div>`;
 }
 function refreshSummary(){
  if(!who)return;
  const old=who==='elder',last=rows.at(-1),inbox=$('#family84')?.closest('details');
  let read=0;
  try{read=Number(localStorage.getItem(readKey()))||0}catch{}
  const unread=rows.filter(row=>row.from!==who&&row.id>read).length;
  const targets=old?['#find11','#family11 [data-letter]']:['#focus84'];
  for(const selector of targets){
   const btn=$(selector);
   if(!btn)continue;
   if(!btn.dataset.label13)btn.dataset.label13=btn.getAttribute('aria-label')||btn.textContent;
   if(unread)btn.dataset.unread13=unread>9?'9+':unread;
   else delete btn.dataset.unread13;
   btn.setAttribute('aria-label',btn.dataset.label13+(unread?'，有'+unread+'条新留言':''));
  }
  if(!inbox)return;
  const summary=inbox.querySelector('summary');
  const prefix=last?.from===who?'我':'妈妈';
  const preview=last?prefix+' · '+(last.blob?'语音 '+last.seconds+' 秒':last.text):'';
  inbox.classList.add('messages13');
  inbox.classList.toggle('unread13',!!unread);
  summary.innerHTML=icon('chat')+'<strong>亲情留言</strong>'+(unread?'<b>'+unread+' 条未读</b>':'')+
   (last?'<time>'+time(last.at)+'</time>':'')+'<i aria-hidden="true"></i>'+
   (last?'<span>'+esc(preview)+'</span>':'');
  if($('#clear84'))$('#clear84').hidden=!last;
 }
 function readMessages(){
  const feed=$('#letters84');
  if(!who||!feed||!rows.length||document.hidden||feed.closest('details:not([open]), dialog:not([open])')||!feed.clientHeight)return;
  const rect=feed.getBoundingClientRect();
  if(rect.top>=innerHeight||rect.bottom<=0||feed.scrollHeight-feed.scrollTop-feed.clientHeight>32)return;
  const id=rows.at(-1).id;
  try{
   if(Number(localStorage.getItem(readKey()))>=id)return;
   localStorage.setItem(readKey(),String(id));
  }catch{return}
  refreshSummary();
 }
 async function load(live=false){
  if(!who)return;
  const n=++serial,initial=rows.at(-1)?.id||0;
  try{
   const data=await store('getAll');
   if(n!==serial||!who)return;
   rows=data;
   const feed=$('#letters84');
   if(!feed)return;
   const playing=feed.querySelector('.playing84')?.dataset.hear;
   const keepPosition=live&&feed.scrollHeight-feed.scrollTop-feed.clientHeight>32;
   const y=feed.scrollTop;
   feed.innerHTML=data.map(bubble).join('')||`<div class="empty84">${who==='elder'?'想和孩子说点什么？':'还没有留言'}</div>`;
   feed.scrollTop=keepPosition?y:feed.scrollHeight;
   refreshSummary();
   readMessages();
   const active=playing&&feed.querySelector('[data-hear="'+playing+'"]');
   if(active){active.dataset.original=active.textContent;active.textContent='停止播放';active.classList.add('playing84')}
   const m=rows.at(-1);
   if(!m){if(live&&!Talk84.isOpen())stop();return}
   if(live&&m.id>initial&&m.from!==who){
    note('');
    if(who==='elder'&&automatic&&!Talk84.isOpen()&&!urgent&&!dialog.open&&!$('#call13[open]')&&!document.hidden)play(m,$('[data-hear="'+m.id+'"]'),true);
   }
  }catch{note('浏览器无法读取本地留言，请检查存储权限。')}
 }
 window.addEventListener('storage',e=>{if(e.key===signal)load(true);else if(e.key===readKey())refreshSummary()});
 document.addEventListener('visibilitychange',readMessages);
 window.addEventListener('scroll',readMessages,{passive:true});
 window.addEventListener('pageshow',()=>load());
 async function write(m){
  const peer=member,from=who;if(!from)return false;
  try{await store(m?'add':'clear',m?{...m,at:Date.now(),from}:undefined)}
  catch{note('保存失败，请检查浏览器存储空间。');return false}
  try{localStorage.setItem(signal,Date.now()+'-'+Math.random())}catch{}
  if(who===from&&member===peer){await load();note(m?'已发送':'已清空亲情留言')}
  return true;
 }
 function release(){
  clearInterval(interval);
  if(rec?.state==='recording')rec.stop();
  stream?.getTracks().forEach(t=>t.stop());stream=null;rec=null;
 }
 function cancel(){
  recordToken++;waitingForMic=false;release();stop();clip=null;
  if(dialog.open)dialog.close();
 }
 function endSession(){
  Talk84.close();
  if(!who)return;
  if(who==='elder'&&location.hash!=='#elder')automatic=false;
  serial++;cancel();$('#inbox84')?.close();$('#inbox84')?.remove();$('#open84')?.remove();who='';rows=[];
 }
 function prompt(title,body,actions){
  dialog.innerHTML=`<button id="discard84" class="back12">返回</button><h2>${title}</h2><p>${body}</p><div>${actions}</div>`;
  $('#discard84').onclick=cancel;
  if(!dialog.open)dialog.showModal();
 }
 dialog.oncancel=e=>{e.preventDefault();cancel()};
 async function record(){
  if(document.hidden)return;
  cancel();const token=recordToken;
  waitingForMic=true;
  prompt('语音留言','请允许使用麦克风。','');
  try{
   const media=await navigator.mediaDevices.getUserMedia({audio:true});
   if(token!==recordToken){media.getTracks().forEach(t=>t.stop());return}
   waitingForMic=false;
   stream=media;
   const device=rec=new MediaRecorder(media),parts=[];
   device.ondataavailable=e=>{if(e.data.size)parts.push(e.data)};
   device.onerror=()=>{if(token===recordToken){cancel();note('录音中断，请重试。')}};
   device.onstop=()=>{
    if(token!==recordToken)return;
    release();
    if(!parts.length){cancel();note('没有录到声音，请重试。');return}
    clip={blob:new Blob(parts,{type:device.mimeType||parts[0].type}),seconds:Math.max(1,Math.round((Date.now()-start)/1000))};
    prompt('要发这条语音吗？',clip.seconds+' 秒','<button id="preview84">▶ 试听</button><button class="main8" id="post84">发送语音</button>');
    $('#preview84').onclick=e=>play(clip,e.target);
    $('#post84').onclick=async e=>{e.target.disabled=true;stop();const ok=await write(clip);if(token===recordToken){if(ok)cancel();else{e.target.disabled=false;dialog.querySelector('p').textContent='未能保存，请重试。'}}};
   };
   const start=Date.now();device.start();
   prompt('请说话','正在录音 · 最长 60 秒','<button id="finish84" class="main8">说完了</button>');
   $('#finish84').onclick=release;
   interval=setInterval(()=>{const sec=Math.floor((Date.now()-start)/1000);dialog.querySelector('p').textContent='正在录音 · '+sec+' / 60 秒';if(sec>=60)release()},250);
  }catch{
   if(token!==recordToken)return;
   waitingForMic=false;
   release();prompt('麦克风暂时不可用','请允许浏览器使用麦克风，或改用文字留言。','<button class="main8" id="type84">用文字回复</button>');
   $('#type84').onclick=()=>{cancel();$('#text84').focus()};
  }
 }
 document.addEventListener('visibilitychange',()=>{
  if(!document.hidden||!who)return;
  if(waitingForMic){
   cancel();
   note('页面已切到后台，已取消录音请求。');
   return;
  }
  // 结束采集，保留 onstop 的试听和手动发送流程。
  if(rec)release();
  if(sound||document.querySelector('.playing84'))stop();
 });
 window.addEventListener('pagehide',cancel);
 function panel(old){
  const phrases=old?['有空回个电话','记得吃饭']:['妈，今天怎么样？','晚点给您打电话'];
  return `<section id="family84" class="paper84 ${old?'senior84':''}">
  ${old?'<div class="head84"><h2>给孩子留言</h2><button id="auto84" aria-pressed="'+automatic+'">'+(automatic?'自动读出 · 开':'自动读出 · 关')+'</button></div>':''}
  <div id="letters84" role="log" aria-label="亲情留言"></div>
  <div class="suggest84">${phrases.map(t=>`<button data-say aria-label="发送：${t}">${t}</button>`).join('')}</div>
  <form id="form84"><button type="button" id="mic84" aria-label="录制语音留言">${icon('mic')}语音</button><input id="text84" aria-label="文字留言" maxlength="500" placeholder="${old?'写留言':'给妈妈留言'}"><button class="main8">发送</button></form>
  <footer class="foot13"><div id="note84" role="status"></div>${old?'':'<button id="clear84" hidden>清空留言</button>'}</footer></section>`;
 }
 function selectMember(){return member}
 function callFamily(){
  stop();
  if(window.Call13?.family)return window.Call13.family();
  prompt(who==='elder'?'给孩子打电话':'给妈妈打电话','仅演示通话，不会拨出电话。','<button id="connect84" class="main8">模拟接通</button>');
 }
 function revealMessages(){
  const feed=$('#letters84');
  if(!feed)return;
  feed.scrollTop=feed.scrollHeight;
  readMessages();
 }
 function foldSecondary(controls){
  const more=controls.querySelectorAll('[data-act=dial],[data-act=take],[data-act=cancelVisit],[data-act=transfer]');
  if(!more.length)return;
  const extra=document.createElement('details');
  extra.className='otherFamily13';
  extra.innerHTML='<summary>更多处理方式</summary><div></div>';
  extra.querySelector('div').append(...more);
  controls.after(extra);
 }
 function mount(r,s,describe,ask){
  who=r;urgent=s.urgent&&s.phase!=='done';
  const old=r==='elder',side=$('.side82'),card=$('.box8');
  if(!old){
   const controls=card.querySelector('.buttons8');
   const result=controls.querySelector('[data-act=dial]');
   const dial=document.createElement('button');
   dial.id='dial84';dial.textContent=result?.textContent||'给妈妈打电话';
   dial.onclick=callFamily;
   // Reaching another tab says nothing about the person's safety.
   if(result){result.textContent='登记通话结果';result.className=''}
   dial.className='main8';dial.insertAdjacentHTML('afterbegin',icon('phone'));
   card.querySelector('.copy8').insertAdjacentHTML('beforeend','<div class="actions84"><button id="focus84">'+icon('chat')+'给妈妈留言</button></div>');
   $('.actions84').prepend(dial);
   foldSecondary(controls);
   if(!controls.children.length)controls.remove();
   const active=s.room.cases.find(x=>!x.end);
   const timeline=s.trail.map(row=>[row[0],describe(row)]);
   if(s.scene==='daily'&&!s.sos12)timeline.length=0;
   const lines=timeline.reverse().map(([t,msg])=>`<li><time>${t}</time><span>${esc(msg)}</span></li>`).join('');
   side.querySelector('.log8')?.remove();
   card.insertAdjacentHTML('afterend',`<div class="cols84"><div class="left84">
    <section class="paper84"><h2>${icon('clock')}今日动态</h2><ol>${lines}</ol></section>
    <button data-pick class="guard84">${icon('people')}守护联系人 <span>查看 ›</span></button>
    ${active?'<a class="assist84" href="#child/'+active.contact+'">查看与'+People83.name(active.contact)+'的协助消息 →</a>':''}
    </div>${panel(false)}</div>`);
   $('#focus84').onclick=()=>{$('#text84').focus();$('#family84').scrollIntoView({block:'center'})};
   queueMicrotask(()=>{
    const messages=$('#family84')?.closest('details');
    if(!messages)return;
    messages.ontoggle=()=>{if(messages.open)revealMessages()};
    refreshSummary();
   });
  }else{

   const controls=card.querySelector('.buttons8');
   const help=controls.querySelector('[data-act=help]');
   controls.innerHTML='<button id="daughter84" class="main8">'+icon('phone')+'联系家人</button>';
   const talk=document.createElement('button'),sos=help||document.createElement('button');
   talk.id='speak84';talk.innerHTML=icon('mic')+'和小安说话';talk.className='good8';
   talk.onclick=()=>{stop();Talk84.open(s,card.querySelector('h1').textContent,ask)};
   sos.textContent='我需要帮助';sos.className='risk8';
   if(!help)sos.onclick=()=>$('#find11').click();
   controls.append(talk,sos);
   $('#daughter84').onclick=callFamily;
   $('#mailplace').insertAdjacentHTML('beforeend','<button id="open84" aria-label="打开家人留言" title="家人留言">'+icon('chat')+'</button>');
   document.body.insertAdjacentHTML('beforeend','<dialog id="inbox84" aria-label="家人留言"><button id="close84">返回</button>'+panel(true)+'</dialog>');
   const inbox=$('#inbox84');
   $('#open84').onclick=()=>{inbox.showModal();revealMessages()};
   $('#close84').onclick=()=>inbox.close();
   inbox.onclose=stop;
  }
  const input=$('#text84');
  $('#letters84').addEventListener('scroll',readMessages,{passive:true});
  input.value=drafts[r+member]||'';input.oninput=()=>drafts[r+member]=input.value;
  let pending=false;
  $('#form84').onsubmit=async e=>{
   e.preventDefault();const text=input.value.trim();if(pending)return;if(!text){note('请先输入留言。');input.focus();return}
   pending=true;if(await write({text})&&input.value.trim()===text){input.value='';drafts[r+member]=''}pending=false;
  };
  $('#family84').onclick=e=>{
   const b=e.target.closest('button');if(!b)return;
   if(b.dataset.hear)play(rows.find(x=>x.id===Number(b.dataset.hear)),b);
   if(b.hasAttribute('data-say')){b.disabled=true;write({text:b.textContent}).finally(()=>{b.disabled=false})}
   if(b.id==='mic84')record();
   if(b.id==='clear84'){
    prompt('清空亲情留言？','将删除这台浏览器里双方的文字和录音，保留守护记录。','<button id="erase84" class="risk8">清空留言</button>');
    $('#erase84').onclick=()=>{cancel();write(null)};
   }
   if(b.id==='auto84'){
    automatic=!automatic;b.setAttribute('aria-pressed',String(automatic));b.textContent=automatic?'自动读出 · 开':'自动读出 · 关';
    if(!automatic)stop();else note('停留在此页时，自动播放新留言。');
   }
  };
  load();
 }
 dialog.addEventListener('click',e=>{
  if(e.target.id==='connect84')prompt(who==='elder'?'已接通'+member+'的电话':'已接通妈妈的电话','模拟通话中','<button class="risk8" id="hang84">挂断</button>');
  if(e.target.id==='hang84')cancel();
 });
 return {mount,endSession,selectMember,pausePlayback:stop};
})();
