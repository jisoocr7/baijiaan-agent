// 演示数据只存在于本页，不连接家庭会话。
document.getElementById('storyBack12').onclick=()=>{
 if(document.referrer.startsWith(new URL('rc8.html',location.href).href)&&history.length>1)history.back();
 else location.assign('rc8.html#home');
};
const frames=[
 ['06:50','平日作息',0,9,'每天早上，一壶热水','72 岁的王奶奶一个人住。每天这个时候，她都会走进厨房，烧上一壶水。今天，水壶还没响。','早上好，王奶奶。','智能插座还没有用电记录。一次作息变化不足以判断危险，小安先等一等。','长期记忆 · 个人作息基线','看看今天'],
 ['07:10','主动问候',0,11,'比平时晚了 20 分钟','家里还没有往常的动静。小安先通过音箱问候王奶奶，没有打扰在外地的孩子。','王奶奶，早上好！今天睡得怎么样？','先检查插座是否正常，再对照平时的作息。设备正常、活动仍未出现，先问本人。','MCP · check_sensor_health','等她回答'],
 ['07:15','电话确认',0,10,'音箱没有等到回答','王奶奶也许没听见。百家安换了一种方式，尝试拨打她的手机。','王奶奶，您的手机响了。','没有听到回答，也可能是人不在音箱旁边。换用电话再确认一次。','openJiuwen · 流程编排与等待','电话没接通'],
 ['07:18','通知子女',1,14,'孩子收到了平安提醒','手机也没人接。孩子第一次收到提醒，一眼就能看到小安已经做过哪些尝试。','家人已收到提醒，您可以随时报平安。','问候和电话都没有得到回应，才把时间线和需要做的事告诉子女。','openJiuwen · 分级通知','立即回拨'],
 ['07:20','请求协助',1,10,'再打一次，还是没人接','孩子离家很远，想请住在附近的邻居去敲敲门。','家人正在想办法联系您。','回拨未接通，家人可以请附近的人帮忙。只向邻居提供上门核实所需的信息。','协助请求 · 最小必要信息','请邻居上门'],
 ['07:22','邻居回应',2,10,'邻居收到一条请求','邻居看到请求，可以答应帮忙，也可以说明暂时不方便。','家人请了邻居来看您。','收到请求不等于已经到场。邻居答应后，家人能看到进展，提醒仍会保留。','openJiuwen · 协作状态同步','我去看看'],
 ['07:33','上门核实',2,12,'门开了，王奶奶在家','邻居敲开了门。王奶奶说昨晚睡得晚，今天多睡了一会儿。孩子等着邻居的消息。','王奶奶，邻居来看您了。','到场不代表安全。邻居当面了解情况，向家人反馈后，再由家人确认结果。','人工核实 · 等待家属确认','向家人报平安'],
 ['07:33','确认平安',1,0,'妈妈平安，家人放心了','邻居见到了妈妈，孩子也确认了情况。小安结束了这次提醒，继续留意家里的日常。','王奶奶，家人知道您平安了。','本人情况已经核实，这次提醒可以结束。没有摄像头，也不需要老人签到或佩戴设备。','openJiuwen · 结束本次守护流程','重新体验']
];
const $=s=>document.querySelector(s),tabs=[...document.querySelectorAll('.view-tabs button')];
let i=0,role=0,timer=null,transition=null,started=false,branch='',sound=!!window.speechSynthesis,voice;
const ends={
 safe:['已确认平安','王奶奶回答了小安','王奶奶说自己只是起晚了。这次问安到这里就结束，孩子和邻居都没有收到提醒。','本人已明确回应，取消后续电话和通知。','本人回应 · 结束问安'],
 help:['紧急求助','小安立即提醒家人','王奶奶主动求助。小安跳过日常问安的等待，直接通知子女，等待家人核实。','紧急求助由规则直接分流，不等待大模型判断。这里的零 Token 仅指紧急分流这一步。','MCP · route_iot_event · 紧急直达'],
 backup:['改请亲友','邻居暂时去不了','孩子收到反馈，可以联系备用联系人。家人的情况还没确认，提醒继续保留。','一位邻居不方便，不代表事情已经解决。需要另找亲友协助。','协助流程 · 备用联系人'],
 check:['继续确认','家人还需要再问问','邻居已经反馈现场情况。孩子需要再和妈妈通话，提醒暂时保留。','现场情况没有确认清楚，不能标记为平安。','人工核实 · 保留提醒'],
 danger:['紧急反馈','邻居发现紧急情况','家人收到紧急反馈，需要马上跟进。此时不会显示已确认平安。','现场发现危险，优先传递紧急消息，不自动结束提醒。','紧急事件 · 优先通知'],
 contacted:['等待回复','已请亲友帮忙','家人正在等对方的回复。协助有了进展，仍需确认王奶奶的情况。','在收到明确的核实结果前，始终保留提醒。','协助流程 · 等待核实'],
 calling:['回拨未接','电话没有接通','家人可以请附近的亲友帮忙，提醒仍然保留。','回拨没有得到回应，需要继续跟进。','协助流程 · 联系亲友']
};
const action=(label,key,kind='')=>'<button class="'+kind+'" data-do="'+key+'">'+label+'</button>';
const card=(head,title,info,buttons='')=>'<div class="j-card"><div class="j-card-head">'+head+'<time>'+frames[i][0]+'</time></div><h3>'+title+'</h3>'+info+(buttons?'<div class="j-buttons">'+buttons+'</div>':'')+'</div>';
const note=s=>'<p>'+s+'</p>';
const timeline=[['21:40','昨晚电视关闭，进入夜间休息'],['06:50','平时妈妈会起床烧水'],['07:10','小安问候，没有听到回答'],['07:15','拨打妈妈的手机，无人接听'],['07:18','已提醒你，请尽快回拨']];
function actor(){
 const closed=branch==='safe'||(!branch&&i===7);
 if(role===0){
  const msg=branch?(closed?'谢谢您，知道您平安就好。':branch==='help'?'收到您的求助，已提醒家人。':'家人正在跟进。'):frames[i][6];
  if(i===0)return '<div class="j-device"><span>厨房 · 电水壶</span><b>今天还没用电</b></div>';
  return '<div class="j-elder">'+Xiaoan.slot('card')+'<div class="j-bubble">'+msg+'</div></div>'+
  (!branch&&[1,2].includes(i)?'<div class="j-buttons">'+action(i===1?'体验老人回应':'体验电话接通','safe','ok')+action('体验老人求助','help','red')+'</div>':'');
 }
 if(role===1){
  if(closed)return '<div class="j-finale">'+Xiaoan.slot('card')+card('百家安 · 平安提醒',branch?'没有新提醒':'妈妈已确认平安',note(branch?'今天还没有需要跟进的事。':'邻居见到了妈妈，她今天只是起晚了。'))+'</div>';
  if(branch)return card('百家安 · 家人提醒',ends[branch][1],note(ends[branch][2]),['help','danger','check'].includes(branch)?action('立即回拨','calling','blue'):['calling','backup'].includes(branch)?action('联系备用联系人','contacted','blue'):'');
  if(i<3)return card('我的家','还没有新提醒',note('不用一直看手机，有需要时小安会提醒你。'));
  if(i===3)return card('百家安 · 平安提醒','妈妈今早还未检测到晨间活动',timeline.map(([t,s])=>'<div class="j-row"><time>'+t+'</time>'+s+'</div>').join(''),action('立即回拨','advance','blue')+action('联系邻居','invite'));
  if(i===4)return card('百家安 · 通话记录',retried?'还是没接通，请邻居帮忙吧':'妈妈没有接电话',note('要不要请附近的邻居帮忙看看？'),action('再打一次','retry')+action('请邻居上门','advance','blue'));
  return card('百家安 · 邻里协助',i===5?(accepted?'邻居答应去看看了':'已请邻居帮忙'):(reported?'邻居说妈妈没事':'邻居到了，正在核实'),note(i===5?(accepted?'等邻居到了再确认。':'正在等邻居答复。'):(reported?'妈妈今天起晚了。请确认情况后结束提醒。':'等邻居反馈后，再确认妈妈的情况。')),reported?action('确认妈妈平安','finish','blue'):'');
 }
 if(branch==='safe'||i<5)return card('邻里协助','暂无协助请求',note('需要帮忙时，你会在这里收到消息。'));
 if(branch||closed||reported)return card('邻里协助',closed?'家人已确认平安':feedback==='backup'?'已告诉家人你不方便':feedback==='danger'?'已向家人报告紧急情况':'已向家人反馈',note('谢谢你关心王奶奶。'));
 if(i===5)return card('邻里协助请求',accepted?'正在去王奶奶家':'能帮忙看看王奶奶吗？',note(accepted?'家人知道你要来了。到了以后，请告诉他们一声。':'家人暂时联系不上她，想请你上门确认一下。'),accepted?action('我已到达','arrive','blue'):action('我去看看','accept','blue')+action('暂时不方便','backup'));
 return card('邻里协助 · 已到达','王奶奶现在怎么样？',note('请把你看到的情况告诉家人。'),action('见到本人，情况正常','report','ok')+action('请家人再联系','check')+action('发现紧急情况','danger','red'));
}
let accepted=false,reported=false,retried=false,feedback='';
let remaining=0,deadline=0,held=false;
function quiet(){if(voice){voice=null;Xiaoan.stop()}}
function narrate(){
 quiet();if(!sound||!window.speechSynthesis)return;
 voice=new SpeechSynthesisUtterance(i===1&&!branch?frames[i][6]:branch?ends[branch][2]:frames[i][5]);
 voice.lang='zh-CN';voice.rate=1;
 voice.onerror=e=>{if(e.target===voice){sound=false;audioLabel()}};
 if(role===0&&i===1&&!branch)Xiaoan.play(voice);else speechSynthesis.speak(voice);
}
function audioLabel(){
 $('#sound').textContent=sound?'声音开':'声音关';$('#sound').setAttribute('aria-pressed',String(sound));
 if(!window.speechSynthesis)$('#sound').hidden=true;
}
const pictures=[
 ['home','王奶奶的家，厨房有电水壶和智能插座，客厅有音箱与电视，门口有门磁，卧室有感应器'],
 ['greet','07:10，王奶奶还在睡觉，床边音箱亮起'],
 ['phone','07:15，王奶奶床边的手机响起'],
 ['son','在外地的孩子看到了手机上的提醒'],
 ['visit','07:33，邻居来到床边，见到王奶奶']
];
function showPicture(){
 const home=branch==='safe'||branch==='danger'||branch==='check';
 const k=home?0:branch?3:[0,1,2,3,3,0,4,4][i];
 const box=$('#picture');
 box.className=pictures[k][0]+(i===5&&!branch?' doorway':'');box.setAttribute('aria-label',pictures[k][1]);
 box.innerHTML=k===0?['智能插座','语音终端','入户门磁','毫米波感应','电视'].map((name,n)=>'<span class="point point-'+n+'">'+name+'</span>').join('')+'<span class="brain">openJiuwen</span>':'';
}
function paint(){
 showPicture();
 const [time,name,owner,seconds,title,story]=frames[i],alt=ends[branch];
 const done=i===7||!!branch;
 tabs.forEach((t,n)=>t.setAttribute('aria-pressed',String(n===role)));
 $('#actor').innerHTML=actor();
 const current=reported?1:owner;
 const next=alt?'回到主线':role!==current?'查看'+tabs[current].textContent+'视角':reported?'确认妈妈平安':accepted?'邻居到达':i===3?'查看回拨结果':i===4?'查看邻居收到的请求':i===5?'接受请求':frames[i][9];
 const desc=alt?alt[2]:reported?'邻居已经反馈平安。孩子确认妈妈的情况后，就可以结束这次提醒。':accepted?'邻居答应帮忙，孩子能看到进展。下一步，等邻居到达。':story;
 $('#scene').innerHTML='<div class="j-time">'+time+'<span>'+ (alt?alt[0]:name)+'</span></div><h2>'+(alt?alt[1]:reported?'孩子收到了好消息':accepted?'邻居正在赶来':title)+'</h2><p>'+desc+'</p>'+
 (i===7?'<div class="j-recap">发现变化 → 问候本人 → 联系家人 → 上门核实<br><strong>你不在家时，小安替你多问候一声。</strong></div>':'');
 $('#move').innerHTML='<button id="advance">'+next+' →</button>';
 $('.j-narrative').classList.toggle('show-alert',role===1&&i===3&&!branch);
 $('#moments').innerHTML=frames.map(([t,n],k)=>'<button data-step="'+k+'" aria-current="'+(k===i?'step':'false')+'" class="'+(k<i?'past':'')+'"><time>'+t+'</time><strong>'+n+'</strong></button>').join('');
 $('#position').textContent=branch?'互动分支':(i+1)+' / 8';
 $('#prev').disabled=i===0&&!branch;$('#next').disabled=i===7;
 $('#next').textContent=branch?'回到主线 ›':'下一步 ›';
 $('#play').textContent=timer?'Ⅱ 暂停播放':branch?'▶ 继续主线':done?'↻ 重新体验':started?'▶ 继续播放':'▶ 一键体验完整故事 · 约 80 秒';
 const safe=branch==='safe'||i===7,urgent=feedback==='danger'||['help','danger'].includes(branch);
 Xiaoan.set({enabled:true,alert:safe||!i?null:{status:urgent?'EMERGENCY_TRIGGERED':i>=3&&i!==6?'WAITING_CHILD_CONFIRM':'WAITING_ELDER_REPLY'},confirmed:safe,interaction:urgent?'emergency':i===1?'greeting':i===2?'listening':'idle'});
}
function pause(hold=false){
 if(hold&&timer){
  remaining=Math.max(1,deadline-performance.now());
  if(voice&&window.speechSynthesis?.speaking){speechSynthesis.pause();held=true}
 }else if(!hold){
  remaining=0;quiet();
  if(held)window.speechSynthesis?.resume();
  held=false;
 }
 clearTimeout(transition);clearTimeout(timer);timer=null;
}
function run(ms){
 deadline=performance.now()+ms;
 timer=setTimeout(()=>jump(i+1,true),ms);
 if((i===5&&!accepted)||(i===6&&!reported)){
  const untilChange=ms-5000;
  transition=setTimeout(()=>{
   if(i===5)accepted=true;else {reported=true;role=1}
   paint();
  },Math.max(0,untilChange));
 }
}
function jump(n,auto=false){
 pause();started=true;i=Math.max(0,Math.min(7,n));role=frames[i][2];branch='';accepted=reported=retried=false;feedback='';
 if(auto&&i<7)run(frames[i][3]*1000);
 paint();if(auto)narrate();
}
function choose(k){pause();started=true;role=k;paint()}
function advance(){
 if(branch)return jump(i);
 if(role!==(reported?1:frames[i][2]))return choose(reported?1:frames[i][2]);
 if(i===7)return jump(0,true);
 if(i===5&&!accepted)return interact('accept');
 if(i===6&&!reported)return interact('report');
 jump(i+1);
}
function interact(key){
 pause();started=true;
 if(key==='advance')return advance();
 if(key==='invite')return jump(5);
 if(key==='arrive')return jump(6);
 if(key==='finish')return jump(7);
 if(key==='retry'){retried=true;paint();return}
 if(key==='accept')accepted=true;
 else if(key==='report'){reported=true;role=1}
 else if(ends[key]){if(['backup','danger','check'].includes(key))feedback=key;branch=key;role=key==='safe'?0:1}
 paint();
}
$('#actor').onclick=e=>{const btn=e.target.closest('[data-do]');if(btn)interact(btn.dataset.do);else if(e.target.closest('.xa')){pause();$('#play').textContent=i===7?'↻ 重新体验':started?'▶ 继续播放':'▶ 一键体验完整故事'}};
$('#move').onclick=e=>{if(e.target.closest('#advance'))advance()};
$('#play').onclick=()=>{
 if(timer){pause(true);paint();return}
 if(remaining){
  run(remaining);remaining=0;
  if(held)window.speechSynthesis?.resume();
  held=false;paint();return;
 }
 if(i===7)return jump(0,true);
 if(!branch&&(accepted||reported))return jump(i+1,true);
 jump(i,true);
};
tabs.forEach((t,n)=>t.onclick=()=>choose(n));
$('#moments').onclick=e=>{const t=e.target.closest('button');if(t)jump(+t.dataset.step)};
$('#prev').onclick=()=>jump(branch?i:i-1);
$('#next').onclick=()=>jump(branch?i:i+1);
$('#story-reset').onclick=()=>{jump(0);started=false;paint()};
$('#sound').onclick=()=>{sound=!sound;audioLabel();if(!sound){quiet();if(held)window.speechSynthesis?.resume();held=false}else if(timer)narrate()};
$('#why').onclick=()=>{
 if(timer)pause(true);else if(!remaining)quiet();paint();const alt=ends[branch];
 $('#logic-body').innerHTML='<small>故事讲解 · 第 '+(i+1)+' 幕</small><h2 id="logic-title">'+(alt?alt[1]:frames[i][4])+'</h2><p>'+(alt?alt[3]:frames[i][7])+'</p><details><summary>查看技术详情</summary><strong>'+(alt?alt[4]:frames[i][8])+'</strong><p>openJiuwen 协调设备检查、风险判断和家人通知。这里只展示预设逻辑，本地体验不调用云端服务。</p></details>';
 const details=$('#logic-body details');
 const src=i===3&&!branch?'story9':'story11';
 const link=document.createElement('a');
 link.href='assets/'+src+'.png';link.target='_blank';link.rel='noopener';
 link.textContent=src==='story9'?'查看初赛提醒卡原图 ↗':'查看初赛决策流程图 ↗';
 details.append(document.createElement('br'),link);
 $('#logic').showModal();
};
$('#screen').hidden=!document.fullscreenEnabled;
$('#screen').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch{$('#screen').hidden=true}};
document.onfullscreenchange=()=>$('#screen').textContent=document.fullscreenElement?'退出全屏':'全屏';
document.addEventListener('visibilitychange',()=>{if(document.hidden&&timer){pause(true);paint()}else if(document.hidden&&!held)quiet()});
window.addEventListener('pagehide',()=>pause());
audioLabel();paint();
