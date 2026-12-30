// 固定联系人，家庭事件与邻里协助分别结束。仅存放本地演示数据。
const Room82=(()=>{
 const html=v=>String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
 const stamp=t=>new Date(t).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false});
 const {selected,name}=People83;
 let trailText=()=>'';
 const peer=(r,id)=>r==='child'?name(id):'王奶奶的家人';
 const active=s=>s.room.cases.find(c=>!c.end&&c.contact===selected(s));
 const drafts=new Map();
 const words={call:'我联系上妈妈了，正在确认情况。',invite:'李阿姨，能麻烦您去看看妈妈吗？',accept:'我去看看。',decline:'抱歉，我现在去不了。',arrive:'我到门口了。',well:'见到王奶奶了，她看起来很好。',door:'我敲了门，还没人回应。',contact:'请再联系一下王奶奶。',danger:'现场有紧急情况，请马上处理。',cancelVisit:'这次先不用过去了，谢谢您。',safe:'我已确认妈妈平安，谢谢您！',handled:'事情已处理好，谢谢您。',transfer:'专业人员已接手，谢谢您。'};
 const progress={call:'家属已联系上本人',invite:'等待回复',accept:'正在前往',arrive:'已到门口',well:'等待家属核实',door:'无人回应，需跟进',contact:'请家属联系',danger:'紧急跟进',help:'紧急跟进'};
 const endings={handoff:'已改请他人',decline:'暂时无法前往',cancelVisit:'家属取消协助',safe:'已确认平安',handled:'已核实处理',transfer:'专业人员已接手',reset:'演示已重置，未核实'};
 function append(room,c,from,text,kind='text',at=Date.now(),contact=c?.contact||'li'){
  room.messages.push({contact,from,text,kind,at,caseId:c?.id||null});
 }
 function finish(room,c,id){
  c.end=Date.now();c.result=endings[id];c.status=c.result;
  append(room,c,'system',c.result,'end',c.end);
 }
 function evolve(prev,s,id,who,namesForHistory={}){
  trailText=row=>People83.describe(row,namesForHistory);
  const room=s.room=prev?.room||{cases:[],messages:[]};
  const reset=['voiceCall','voicePay'].includes(id)||id==='request'||id==='new'||id.startsWith('scene-');
  s.eventId=(!prev||reset||prev.phase==='done'&&id==='help')?s.rev:prev.eventId;
  if(prev&&(reset||s.phase==='done')){
   for(const entry of room.cases){
    if(entry.eventId===prev.eventId&&!entry.familyResult){
     entry.familyResult=reset?endings.reset:endings[id]||'已结束';
     entry.familyTrail=(reset?prev:s).trail.map(row=>[row[0],trailText(row)]);
    }
   }
  }
  let c=room.cases.find(x=>!x.end);
  if(c&&id==='invite'){finish(room,c,'handoff');c=null}
  if(c&&(id==='request'||id==='new'||id.startsWith('scene-'))){finish(room,c,'reset');c=null}
  if(id==='invite'||id==='request'||(!prev&&s.visit==='requested')){
   c={contact:People83.current(s),id:s.rev,eventId:s.eventId,start:Date.now(),title:s.urgent?'紧急协助':'晨间问安',status:progress.invite};
   room.cases.push(c);
   append(room,c,'system',c.title+' · 发起协助','start',c.start);
   who='child';id='invite';
  }
  if(c){
   const message=id==='invite'&&s.urgent?'李阿姨，妈妈正在求助，您能尽快去看看吗？':words[id];
   if(message)append(room,c,who,message.replace('李阿姨',name(c.contact)),'action');
   if(id==='help')append(room,c,'system','有新的紧急提醒，请留意安全。','action');
   if(progress[id])c.status=s.urgent?'紧急跟进':progress[id];
   if(endings[id])finish(room,c,id);
  }
  const recent=s.trail.at(-1)?.[0];
  if(recent&&c){
   for(let i=room.messages.length-1;i>=0;i--){
    const row=room.messages[i];
    if(row.caseId!==c.id||row.sceneTime||row.kind==='text')break;
    row.sceneTime=recent;
   }
  }
  return s;
 }
 function bubbles(s,r,filter,contact=selected(s)){
  return s.room.messages.filter(m=>m.contact===contact&&(!filter||m.caseId===filter)).map(m=>{
   const time=m.sceneTime||stamp(m.at);
   if(m.from==='system'&&['start','end'].includes(m.kind)){
    const start=m.kind==='start';
    const label=start?m.text.replace(/ · 发起协助$/,''):m.text;
    return '<div class="notice82 marker82 '+m.kind+'"><strong>'+(start?'协助开始':'协助结束')+'</strong><div>'+html(label)+' · '+time+'</div></div>';
   }
   if(m.from==='system')return `<div class="notice82 ${m.kind}">${time} · ${html(m.text)}</div>`;
   const mine=m.from===r;
   return `<div class="row82 ${mine?'mine82':''}"><small>${mine?'我':peer(r,contact)} · ${time} · ${m.caseId?'协助':'日常'}</small><div class="bubble82">${m.kind==='action'?'<b>进度</b>':''}${html(m.text)}</div></div>`;
  }).join('');
 }
 const scope=s=>active(s)?.id??null;
 const draftKey=(s,r)=>r+':'+selected(s)+':'+(scope(s)||'daily');
 function panel(s,r){
  const c=active(s),list=r==='child'?(c?[]:['谢谢您']):[c?'好的，收到':'不用客气'];
  return `<section class="room82" data-chat="${selected(s)}" aria-label="邻里消息">
   <div class="bar82">${People83.header(s,r)}${r==='child'?Call13.button(selected(s),name(selected(s))):''}<button data-room="history">记录 ›</button></div>
   ${c?`<div class="state82">${c.title} · ${c.status}</div>`:''}
   <div class="feed82" role="log" tabindex="0" aria-label="聊天消息">${bubbles(s,r)}</div>
   <div class="quick82" role="group" aria-label="快捷回复">${list.map(t=>`<button data-phrase="${t}">${t}</button>`).join('')}</div>
   <form id="chat82"><input aria-label="输入消息" maxlength="500" autocomplete="off" placeholder="输入消息…"><button class="main8">发送</button></form>
  </section>`;
 }
 function mount(current,r,send,names){
  trailText=row=>People83.describe(row,names);
  const s=current();
  const form=document.querySelector('#chat82');
  if(!form)return;
  // 只移动该角色当前可用的操作，复用原有确认和写入逻辑。
  const quick=document.querySelector('.quick82');
  const labels={accept:'我去看看',decline:'这次去不了',arrive:'我到门口了',well:'见到本人，情况正常',door:'敲门没人应',contact:'请联系王奶奶',danger:'发现紧急情况',invite:'请您去看看',cancelVisit:'不用过去了',safe:'已确认妈妈平安',transfer:'专业人员已接手',handled:'已核实并处理'};
  const buttons=[...document.querySelectorAll('.side82 .buttons8 [data-act]')];
  const items=buttons.filter(b=>labels[b.dataset.act]&&active(s));
  if(active(s)&&r==='child'&&!s.answer&&!s.urgent&&s.visit!=='well'){
   const call=document.createElement('button');call.dataset.act='call';call.textContent='我联系上妈妈了';items.unshift(call);
  }
  for(const b of items){
   b.textContent=labels[b.dataset.act]||b.textContent;
   if(['invite','transfer'].includes(b.dataset.act))b.classList.add('main8');
   quick.insertBefore(b,quick.querySelector('[data-phrase]'));
  }
  const feed=document.querySelector('.feed82'),input=form.querySelector('input'),key=draftKey(s,r);
  feed.scrollTop=feed.scrollHeight;
  input.value=drafts.get(key)||'';
  input.oninput=()=>{input.setCustomValidity('');drafts.set(key,input.value)};
  let submitting=false;
  form.onsubmit=async e=>{
   e.preventDefault();
   if(submitting)return;
   if(!input.value.trim()){input.setCustomValidity('请先输入消息');input.reportValidity();return}
   submitting=true;
   try{await send(input.value.trim(),key)}finally{submitting=false}
  };
  document.querySelectorAll('[data-phrase]').forEach(b=>b.onclick=()=>send(b.dataset.phrase));
  document.querySelector('[data-room=history]').onclick=()=>history(current(),r);
 }
 function history(s,r,id){
  const d=document.querySelector('#archive82'),family=r==='child';
  const cases=s.room.cases.filter(x=>family||x.contact===selected(s));
  const groups=new Map();
  for(const x of cases){
   if(!groups.has(x.eventId))groups.set(x.eventId,[]);
   groups.get(x.eventId).push(x);
  }
  const events=[...groups.values()],group=events.find(items=>items[0].id===id);
  d.dataset.detail=group?id:'';
  const rows=events.map((items,i)=>{
   const first=items[0],last=items.at(-1);
   const status=family?first.familyResult||'仍在跟进':last.status;
   return `<button data-index="${i}"><strong>${first.title} · ${status}</strong>
    <small>${stamp(first.start)} · ${items.length} 次协助</small>
    <small>${items.map(x=>name(x.contact)+' · '+x.status).join(' → ')}</small></button>`;
  }).reverse().join('');
  let detail='';
  if(group){
   const x=group[0];
   const trail=x.familyTrail||(x.eventId===s.eventId?s.trail.map(row=>[row[0],trailText(row)]):[]);
   detail='<button id="back82">‹ 全部记录</button>';
   if(family)detail+='<p>家庭事件 · '+(x.familyResult||'仍在跟进')+'</p><details><summary>家庭处理经过 · 模拟时间</summary>'+trail.map(([t,a])=>'<p>'+html(t)+'　'+html(a)+'</p>').join('')+'</details>';
   detail+='<div class="feed82">'+group.map((c,i)=>'<section class="attempt83"><h3>第 '+(i+1)+' 次 · '+name(c.contact)+' · '+c.status+'</h3>'+bubbles(s,r,c.id,c.contact)+'</section>').join('')+'</div>';
  }
  d.innerHTML=`<div class="bar82"><strong>${group?group[0].title:'协助记录'}</strong><button id="exit82">返回</button></div>${detail||rows||'<p>还没有协助记录。</p>'}`;
  d.querySelector('#exit82').onclick=()=>d.close();
  d.querySelectorAll('[data-index]').forEach(b=>b.onclick=()=>history(s,r,events[b.dataset.index][0].id));
  if(group)d.querySelector('#back82').onclick=()=>history(s,r);
  if(!d.open)d.showModal();
  d.scrollTop=0;
 }
 function message(s,r,text){
  append(s.room,active(s),r,text,'text',Date.now(),selected(s));
 }
 function sent(s,r,key,text){
  // 等待跨窗口写锁时，输入框可能已经有下一条草稿。
  if(drafts.get(key)?.trim()!==text)return;
  drafts.delete(key);
  const input=document.querySelector('#chat82 input');
  if(input&&draftKey(s,r)===key&&input.value.trim()===text){
   input.value='';input.focus();
  }
 }
 function refresh(s,r){
  updateHistory(s,r);
  const feed=document.querySelector('.room82 .feed82');
  if(!feed)return;
  const follow=feed.scrollHeight-feed.scrollTop-feed.clientHeight<44;
  feed.innerHTML=bubbles(s,r);
  if(follow||s.room.messages.at(-1).from===r)feed.scrollTop=feed.scrollHeight;
 }
 function updateHistory(s,r){
  const d=document.querySelector('#archive82');
  if(d.open)history(s,r,d.dataset.detail);
 }
 return {updateHistory,refresh,evolve,mount,panel,message,sent,active,scope};
})();
