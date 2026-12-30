const Spring=(()=>{
 const $=s=>document.querySelector(s);
 const menu=$('#menu10'),trigger=$('#switch10');
 function toggle(open){
   menu.hidden=!open;
   trigger.setAttribute('aria-expanded',String(open));
 }
 trigger.onclick=()=>toggle(menu.hidden);
 document.addEventListener('click',e=>{
   if(!trigger.contains(e.target)&&(!menu.contains(e.target)||e.target.closest('button,a'))) toggle(false);
 });
 document.addEventListener('keydown',e=>{
   if(e.key==='Escape'&&!menu.hidden){toggle(false);trigger.focus()}
 });
 function clock(){
   if(!$('#now10'))return;
   const t=new Date(),h=t.getHours();
   $('#now10').textContent=t.toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',hour12:false});
   $('#date10').textContent=t.toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'long'}).replace('星期','  星期');
   $('#hello10').textContent=(h<5?'夜深了':h<11?'早上好':h<14?'中午好':h<18?'下午好':'晚上好')+'，王奶奶';
 }

 const notice=$('#message');
 let dismiss;
 new MutationObserver(()=>{
   clearTimeout(dismiss);
   if(notice.textContent) dismiss=setTimeout(()=>notice.textContent='',3200);
 }).observe(notice,{childList:true});
 function render(r,s,label,family){
   const elder=r==='elder', daily=s.phase==='daily';
   document.body.dataset.page=family?'family':r;
   trigger.textContent='本地演示 · '+(elder?'老人端':r==='neighbor'?'协助端':r==='child'?'子女端':label);
   const next=$('#next10');
   next.replaceChildren();
   const guide=$('.guide8 button');
   if(guide&&elder&&guide.dataset.act)next.append(guide);
   const card=$('.box8');
   if(!card)return;
   if(r==='home'||family||elder){
     card.classList.add('valley');
     card.insertAdjacentHTML('afterbegin','<div class="sky" aria-hidden="true"><i></i></div>');
     card.dataset.mood=card.dataset.tone==='danger'?'alarm':s.phase==='fault'?'concern':s.phase==='ask'?'listen':s.phase==='done'&&s.outcome==='safe'?'thumb':'wave';
   }
   if(!elder)return;
   const copy=card.querySelector('.copy8');
   copy.setAttribute('aria-live',daily?'off':'polite');
   if(daily){
     copy.innerHTML='<div class="day10"><span id="date10"></span></div><time id="now10"></time><h1 id="hello10"></h1><p>小安在这儿陪您。</p>';
     clock();
   }else{
     copy.querySelector('.meta8').textContent=s.phase==='ask'?'晨间问安':s.phase==='done'?'本次提醒已结束':s.urgent?'紧急提醒':'小安提醒您';
     if(s.phase==='ask')copy.insertAdjacentHTML('beforeend','<p>点「和小安说话」告诉我吧。</p>');
   }
   const help=$('.elder .risk8');
   help.insertAdjacentHTML('afterbegin','<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="2" aria-hidden="true"><path d="M5 18v-4a7 7 0 1 1 14 0v4M3 20h18M12 2v2M3 5l2 2M21 5l-2 2M9 14a3 3 0 0 1 3-3"/></svg>');
   if($('#open84'))$('#open84').insertAdjacentText('beforeend','留言');
 }
 return {render};
})();
