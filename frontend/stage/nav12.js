// Return changes the view only. Event state belongs to the family.
const Navigation12=(()=>{
 const $=q=>document.querySelector(q);
 let route=location.hash||'#elder', stack=[], returning=false;
 const back=$('#return12');
 function track(){
   const next=location.hash||'#elder';
   if(next!==route){
     if(!returning){
       if(stack.at(-1)===next)stack.pop();
       else stack.push(route);
     }
     returning=false;route=next;
   }
   back.hidden=false;
   back.title=route.startsWith('#child/')?'返回子女首页':stack.length?'返回上一页':route==='#home'?'返回老人端':'返回评委端';
 }
 window.addEventListener('hashchange',track);
 function go(){
   const top=[...document.querySelectorAll('dialog[open]')].at(-1);
   if(top){top.requestClose?top.requestClose():top.close();return}
   const expanded=$('#view8 details[open]');
   if(expanded){expanded.open=false;expanded.querySelector('summary').focus();return}
   const current=location.hash||'#elder';
   const detail=current.startsWith('#child/');
   if(detail){
     while(stack.at(-1)?.startsWith('#child/'))stack.pop();
     if(stack.at(-1)==='#child')stack.pop();
   }
   let to=detail?'#child':stack.pop();
   if(!to||to===current)to=current==='#home'?'#elder':'#home';
   returning=true;location.hash=to;
 }
 back.onclick=go;
 document.addEventListener('keydown',e=>{
   if(e.key==='Escape'&&!$('#menu10').hidden)$('#switch10').focus()
 });
 function finish(r,s){
   track();
   if(r==='elder'){
     const card=$('.elder');
     if(s.urgent&&s.phase!=='done'){
       const tag=card.querySelector('.meta8');
       tag.classList.add('alarm12');
       if(!Care14.alarm(s)&&s.trail.at(-1)[1]==='help'){
         card.querySelector('h1').textContent='家人端已有求助提醒';
         tag.textContent='等待家人回应';
       }
     }
   }
   if(r==='child'){
     const prior=$('.return84');if(prior)prior.remove();
     const log=$('.left84 .paper84 ol');
     if(log&&log.children.length>3){
       log.insertAdjacentHTML('afterend','<button id="more12">查看全部经过</button>');
       log.classList.add('short12');
       $('#more12').onclick=e=>{log.classList.toggle('short12');e.target.textContent=log.classList.contains('short12')?'查看全部经过':'收起'};
     }
   }
   if(r==='neighbor'){
     const sign=$('.neighbor .meta8');
     if(sign)sign.textContent=People83.name(People83.selected(s))+' · 协助端';
   }
 }
 return {finish};
})();
