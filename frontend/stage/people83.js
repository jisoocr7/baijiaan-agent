// 本地体验身份固定在标签页的地址中，切换聊天室不切换其他窗口。
const People83=(()=>{
 const directory={
  li:['李阿姨','同楼层邻居','#5a50ad'],
  zhang:['张叔叔','楼下邻居','#146c63'],
  wang:['王小梅','住在附近的侄女','#975329'],
  chen:['陈女士','社区工作人员','#375891']
 };
 const ids=Object.keys(directory);
 const valid=id=>ids.includes(id);
 const name=id=>directory[valid(id)?id:'li'][0];
 const current=s=>s.contact||'li';
 const selected=s=>{
  const [r,id]=location.hash.slice(1).split('/');
  return valid(id)?id:r==='neighbor'?'li':current(s);
 };
 const path=(r,s)=>['neighbor','child'].includes(r)?r+'/'+current(s):r;
 const avatar=id=>`<span class="avatar83" style="background:${directory[id][2]}">${name(id)[0]}</span>`;
 const label=(id,action)=>action.replaceAll('邻居',name(id));
 const describe=([,action,id],names)=>id?label(id,names[action]||''):names[action]||'';
 const own=(s,id)=>s.room.cases.filter(x=>x.contact===id&&x.eventId===s.eventId);
 function project(s,r){
  if(r!=='neighbor')return s;
  if(selected(s)===current(s)&&!['none','declined','cancelled'].includes(s.visit))return s;
  if(selected(s)===current(s))return {...s,phase:'idle',urgent:false,answer:false};
  const mine=own(s,selected(s)).at(-1);
  return {...s,visit:'none',phase:'idle',urgent:false,answer:false,other:true,previous:mine?.result};
 }
 function list(s,invite,choose){
  const d=document.getElementById('people83'),r=location.hash.startsWith('#neighbor')?'neighbor':'child';
  d.dataset.invite=String(invite);
  const used=id=>own(s,id).length>0;
  const open=s.room.cases.find(x=>!x.end);
  const available=id=>open?.contact!==id;
  const preferred=ids.find(id=>available(id)&&!used(id));
  const heading=r==='neighbor'?'切换体验身份':invite?'请谁去看看？':'联系亲友';
  const note=invite&&open?'发出新请求后，将结束与'+name(open.contact)+'的本次协助。':'';
  d.innerHTML=`<div class="bar82"><strong>${heading}</strong><button id="dismiss83">返回</button></div>
  ${note?'<p>'+note+'</p>':''}
  ${ids.map(id=>{
   const here=location.hash.endsWith('/'+id);
   const hint=r==='neighbor'?'':open?.contact===id?'协助中':invite&&id===preferred?'推荐':used(id)?own(s,id).at(-1).status:'';
   return `<div class="person83">${avatar(id)}<div><strong>${name(id)}</strong> <small>${hint}</small><div>${directory[id][1]}</div></div>
   ${r==='child'?Call13.button(id,name(id)):''}
   <button data-person="${id}" class="${invite&&id===preferred?'main8':''}" ${invite&&!available(id)?'disabled':''}>${invite?(available(id)?'发请求':'协助中'):here?'当前':r==='neighbor'?'切换':'消息'}</button></div>`;
  }).join('')}`;
  d.onclick=e=>{
   if(e.target.id==='dismiss83')return d.close();
   const id=e.target.closest('[data-person]')?.dataset.person;
   if(!valid(id))return;
   d.close();
   if(invite)choose(id);
   else location.hash=r+'/'+id;
  };
  if(!d.open)d.showModal();
 }
 function header(s,r){
  const id=selected(s);
  if(r==='neighbor')return `<button data-pick class="who83">${avatar(id)}${name(id)} · 切换身份 ▾</button>`;
  return `<button data-pick class="who83">${avatar(id)}${name(id)} · 联系人 ▾</button>`;
 }
 function timed(s){
  const a=s.room.cases.find(x=>!x.end);
  return a&&s.visit==='requested'&&Date.now()-a.start>=60000;
 }
 return {ids,valid,name,selected,current,path,describe,label,project,list,header,timed};
})();
