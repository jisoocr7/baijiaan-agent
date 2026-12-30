const Day=(()=>{
 const $=q=>document.querySelector(q);
 const periods={auto:'随时间',morning:'早晨',noon:'午后',night:'夜晚'};
 let preview='auto';
 function clock(){
   const d=new Date(),hour=d.getHours(),period=preview==='auto'?(document.body.dataset.morning==='true'?'morning':hour<6||hour>=18?'night':hour<12?'morning':'noon'):preview;
   document.body.dataset.time=period;
   if($('#now10')){
     $('#now10').textContent=preview==='auto'?d.toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',hour12:false}):{morning:'07:10',noon:'14:30',night:'20:10'}[period];
     $('#date10').textContent=d.toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'long'}).replace('星期','　星期');
     $('#hello10').textContent=({morning:'早上好',noon:'下午好',night:'晚上好'})[period]+'，王奶奶';
   }
   document.querySelectorAll('[data-period]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.period===preview));
   const mark=$('#preview11');
   mark.hidden=preview==='auto';
   mark.textContent=periods[period]+'预览 · 恢复自动';
 }
 $('#switch10').insertAdjacentHTML('beforebegin','<button id="preview11" hidden></button>');
 $('#preview11').onclick=()=>{preview='auto';clock()};
 setInterval(clock,10000);
 document.addEventListener('visibilitychange',clock);
 const options=()=>'<div class="periods">'+Object.entries(periods).map(([key,name])=>'<button data-period="'+key+'">'+name+'</button>').join('')+'</div>';
 $('#prefs11').insertAdjacentHTML('beforebegin',options());
 document.addEventListener('click',e=>{
   if(e.target.dataset.period){preview=e.target.dataset.period;clock()}
 });
 const title={morning:'一个不对劲的早晨',daily:'日常陪伴',ok:'平安回应',co:'一氧化碳报警',gas:'燃气报警',smoke:'烟雾报警',suspicious:'可疑来电',scam:'转账风险',block:'隐私保护',fault:'设备自检'};
 function judge(s,describe){
   const desk=$('.desk8'),result=$('.result8');
   const on=s.phase==='ask',done=s.phase==='done';
   const now=on?'等待本人回应':done?'已结束':s.urgent?'紧急提醒':s.phase==='daily'?'日常守护':s.phase==='fault'?'设备待检查':'跟进中';
   const heading=on?'先问王奶奶一声':s.urgent&&!done?'紧急提醒':s.sos12?'求助已处理':s.roomProof?(done?'本次问安已结束':'请家人核实近况'):title[s.scene];
   const subtitle=on?s.roomProof||(s.noPlug?'雷达问安模拟，等待本人回应。':'平时 06:50 烧水，今天 07:10 仍未见活动。'):describe(s.trail.at(-1));
   const copy=result.querySelector('.copy8');
   copy.innerHTML='<div class="meta8">王奶奶家　·　'+now+'</div><h1>'+heading+'</h1><p>'+subtitle+'</p>';
   const actions=on?'<button data-go="elder">去听小安问候</button>':'<button data-act="new">开始晨间问安 →</button>';
   copy.insertAdjacentHTML('beforeend','<div class="start11">'+actions+'</div>');
   const history=s.trail.map(row=>'<li><time>'+row[0]+'</time><span>'+describe(row)+'</span></li>').join('');
   const old=result.querySelector('.log8');
   const reasoning=s.trail.some(row=>row[1]==='voiceCall'||row[1]==='voicePay')?'本人主动提到风险，经同意提醒家人。只记录风险类型。':s.sos12?'本人主动求助，直接在子女端显示。':old.querySelectorAll('p')[0].textContent;
   old.outerHTML='<section class="route11"><h2>守护经过 <small>本机时间</small></h2><ol>'+history+'</ol><details><summary>查看设备与判断依据</summary><p></p></details></section>';
   $('.route11 p').textContent=s.roomProof||(s.noPlug?'本次使用雷达模拟数据。':on?'插座在线，未见烧水记录。门磁、雷达未见新活动，先向本人确认。':reasoning);
   result.querySelector('.start11').insertAdjacentHTML('afterbegin','<a class="stageLink13" href="stage.html">三端同屏体验 ↗</a>');
   const menu=desk.querySelector('.menu8');
   const scenarios=document.createElement('details');
   scenarios.className='other11';
   scenarios.innerHTML='<summary>更多演示场景</summary>';
   scenarios.append(menu);
   scenarios.insertAdjacentHTML('beforeend','<a class="story12" href="judge.html">观看完整故事 ↗</a>');
   menu.querySelector('[data-act=new]').remove();
   menu.querySelector('[data-act=request]')?.remove();
   menu.querySelector('[data-act=scene-ok]')?.remove();
   if(!['done','daily'].includes(s.phase)){
      copy.querySelector('.start11 [data-act=new]')?.remove();
      copy.querySelector('.start11').insertAdjacentHTML('beforeend','<button data-act="reset">恢复日常</button>');
   }
   menu.insertAdjacentHTML('afterbegin','<button data-act="radar11">门磁和雷达未见新活动</button>');
   if(!on)menu.insertAdjacentHTML('afterbegin','<button data-act="remote11">向已打开的老人端发起问安</button>');
   desk.replaceChildren(result,scenarios);
   result.insertAdjacentHTML('beforebegin','<div class="judgehead11"><strong>家庭守护演示</strong>'+options()+'</div>');
   result.querySelectorAll('.peek8').forEach((item,i)=>{
     const label=item.querySelector('b');
     label.textContent=['王奶奶','子女','邻居'][i]+' ↗';
     if(i===2)label.textContent=People83.name(People83.current(s))+' ↗';
   });
 }
 function fold(el,name){
   if(!el)return;
   const d=document.createElement('details');
   d.className='fold11';d.innerHTML='<summary>'+name+'</summary>';
   el.before(d);d.append(el);return d;
 }
 function view(r,s,family,describe,commit,ask){
   const elder=r==='elder';
   document.body.dataset.morning=String(['morning','ok'].includes(s.scene));
   $('#prefs11').hidden=!elder;
   $('#switch10').textContent=({elder:'演示',child:'子女端',neighbor:'协助端',home:'评委端'})[r];
   document.querySelector('[data-role=home]').textContent='评委端';
   if(r==='home')judge(s,describe);
   if(family){
     const letters=fold($('#family84'),'亲情留言');
     $('#focus84').onclick=()=>{letters.open=true;$('#text84').focus()};
     const contact=$('.guard84');
     const timeline=$('.left84 .paper84');
     if(timeline)timeline.querySelector('h2').lastChild.textContent='今日动态';
     if(contact)contact.innerHTML=contact.innerHTML.replace('守护联系人','联系亲友');
   }
   if(r==='neighbor'){
     const quick=$('.quick82');
     const btns=$('.side82 .buttons8');
     quick.querySelectorAll('[data-act]').forEach(b=>btns.append(b));
     const chat=fold($('.room82'),'与家人联系');
     if(s.phase==='idle'||s.visit==='none')chat.querySelector('summary').textContent='消息与协助记录';
     const sign=$('.neighbor .meta8');
     sign.textContent=People83.name(People83.selected(s))+'　·　邻里协助';
   }
   if(!elder){clock();return}
   const copy=$('.elder .copy8'),avatar=$('#read8');
   const help=$('.elder .risk8');
   const call=$('#daughter84'),mail=$('#open84');
   copy.insertAdjacentHTML('beforeend','<div id="voice11" role="status"></div>');
   const footer=$('.elder .buttons8');
   const familyBtn=document.createElement('button');
   familyBtn.id='find11';
   familyBtn.innerHTML=call.querySelector('svg').outerHTML+'找家人';
   footer.prepend(familyBtn);
   const sheet=document.createElement('dialog');
   sheet.id='family11';sheet.setAttribute('aria-label','找家人');
   sheet.innerHTML='<button id="back11" class="back12">返回</button><h2>联系孩子</h2><div class="relatives12"></div><p>本机体验，不会拨出真实电话</p>';
   document.body.append(sheet);
   call.hidden=mail.hidden=true;
   const people=sheet.querySelector('.relatives12');
   people.innerHTML='<button data-call="孩子">'+call.querySelector('svg').outerHTML+'给孩子打电话</button><button data-letter="孩子">'+mail.querySelector('svg').outerHTML+'给孩子留言</button>';
   familyBtn.onclick=()=>{Talk84.pause();sheet.showModal()};
   sheet.querySelector('#back11').onclick=()=>sheet.close();
   people.onclick=e=>{
     const b=e.target.closest('button');if(!b)return;
     const member=b.dataset.call||b.dataset.letter;
     Family84.selectMember(member);
     (b.dataset.call?call:mail).click();
   };
   const talk=$('#speak84');
   talk.hidden=false;
   talk.innerHTML=talk.querySelector('svg').outerHTML+'<span>和小安说话</span>';
   avatar.title='和小安说话';avatar.setAttribute('aria-label',avatar.title);
   avatar.onclick=e=>{e.stopPropagation();$('#speak84').click()};
   help.lastChild.textContent=help.dataset.act?'求助':'求助中';
   if(!help.dataset.act){help.disabled=true;help.setAttribute('aria-label','正在等待家人回应')}
   if(Care14.risk(s)&&!s.urgent&&s.phase!=='done'){
     copy.querySelector('.meta8').textContent=s.answer?'家人已接听':'已提醒孩子核实';
     familyBtn.lastChild.textContent='打给孩子';
     familyBtn.onclick=()=>{Talk84.pause();call.click()};
   }
   const hint=$('#voice11');
   hint.onclick=()=>{if(hint.dataset.live==='yes'){Talk84.pause();hint.textContent='收音已停 · 点小安说话'}else avatar.click()};
   hint.tabIndex=0;
   hint.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();avatar.click()}};
   if(s.phase==='ask')copy.querySelector('p').textContent='您直接说就好。';
   if(s.phase==='daily')copy.querySelector('p').textContent='小安在这儿陪您。';
   clock();
   Talk84.bind(s,commit);
 }
 return {view};
})();
