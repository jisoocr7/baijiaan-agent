// 本机的虚构家庭。每次操作基于当前版本，过期的页面不能覆盖新反馈。
(()=>{
const $=q=>document.querySelector(q), key='baijiaan.rc15.local.wang.v83';
const roles=['home','elder','child','neighbor'];
const role=()=>roles.find(r=>r===location.hash.slice(1).split('/')[0])||'elder';
const P=People83;
const whoName=s=>P.name(P.current(s));
const describe=row=>P.describe(row,names);
const results={well:'见到本人，情况正常',door:'敲门后无人回应',contact:'需要家人进一步联系',danger:'发现紧急情况'};
const names={handoff:'结束与邻居的本次协助',start:'小安问候王奶奶',timeout:'问候和电话都没有收到回应，已提醒家人',take:'家人正在跟进',miss:'家人回拨，电话未接通',invite:'家人请邻居上门看看',accept:'邻居答应上门',decline:'邻居暂时不方便',arrive:'邻居已到达',backup:'已请其他人帮忙',help:'王奶奶主动求助，已提醒家人',reply:'王奶奶回应了小安',safe:'家人核实后确认平安',transfer:'家人确认专业人员已接手',handled:'家人确认紧急情况已处理',call:'家人已联系上王奶奶',retry:'已再次回拨，仍未接通',backupWell:'备用联系人反馈已见到本人',backupMiss:'备用联系人也没能联系上本人'};
for(const [id,label] of Object.entries(results))names[id]='邻居反馈：'+label;
const dialog=$('#ask');
const onStage=window.parent!==window&&new URLSearchParams(location.search).get('stage')==='1';
if(onStage){
 document.body.classList.add('onStage13');
 if(role()==='elder')window.Demo13=Object.freeze({visible:visible=>Talk84.setVisible(visible),voice(){
   if(!document.querySelector('dialog[open]'))$('#prefs11').click()
 },run(id){
   if(!state||role()!=='elder'||!['remote11','radar11','timeout','scene-daily','scene-suspicious','scene-scam','scene-co','scene-gas','scene-smoke','scene-fault','scene-block','scene-morning','arm15','pause15'].includes(id))return;
   if(id==='timeout'&&(state.phase!=='ask'||state.urgent))return;
   if(!['scene-daily','timeout'].includes(id)&&!['done','daily'].includes(state.phase))return;
   return commit(id,state.rev,'elder');
 }});
}
let state,volatile=false,writing=false;
const uid=()=>Date.now()+'-'+Math.random();
function seed(invited){
 const trail=[['07:10','start']];
 if(invited)trail.push(['07:18','timeout'],['07:19','miss'],['07:20','invite','li']);
 return {contact:'li',scene:'morning',rev:uid(),phase:invited?'follow':'ask',visit:invited?'requested':'none',urgent:false,missed:invited,backup:'',answer:false,trail};
}
function get(){
 if(volatile)return state;
 try{const s=JSON.parse(localStorage.getItem(key));if(s?.rev&&Array.isArray(s.trail))return s}
 catch{volatile=true}
}
function save(s){
 state=s;
 if(!volatile)try{localStorage.setItem(key,JSON.stringify(s))}catch{volatile=true}
}
function button(id,label,kind=''){
 return `<button class="${kind}" data-act="${id}">${label}</button>`
}
const primary=(a,b)=>button(a,b,'main8');
const switchTo=(r,t)=>`<button class="link8" data-go="${r}">${t} →</button>`;
const scenes={
 morning:['晨间未回应','厨房插座 · 未检测到烧水','问候和电话都没接通','已提醒家人回拨'],
 ok:['晨间报平安','语音终端 · 已收到回答','王奶奶说「我很好」','问安结束，无需家人处理'],
 co:['一氧化碳报警','一氧化碳传感器 · 报警','紧急告警直接通知家人','跳过等待，不安排邻居入户'],
 gas:['燃气报警','燃气报警器 · 报警','紧急告警直接提醒家人','不安排邻居入户'],
 smoke:['烟雾报警','烟雾报警器 · 报警','紧急告警直接提醒家人','不安排邻居入户'],
 suspicious:['可疑来电','来电风险提示 · 示例信号','小安提醒先挂断，不转钱','请家人回拨核实'],
 scam:['异常转账','语音终端 · 提到陌生人催转账','小安提醒妈妈暂停转账','请家人打电话核实'],
 block:['可疑指令拦截','语音终端 · 收到可疑指令','有人要求绕过授权读取家庭记录','已拒绝，未分享家庭信息'],
 daily:['日常问候','家庭守护 · 服务已连接','等待新的守护事件','日常陪伴'],
 fault:['设备自检异常','毫米波传感器 · 离线','无法判断房间里是否有人','请家人检查设备连接']
};
Object.assign(names,{suspicious:'可疑来电，提醒家人回拨核实',voiceCall:'妈妈提到可疑来电，请回拨核实',voicePay:'妈妈提到有人催促转账，请回拨核实',gas:'燃气报警，直接提醒家人',smoke:'烟雾报警，直接提醒家人',alarm:'一氧化碳传感器报警，直接提醒家人',risk:'小安提醒暂停转账，请家人核实',block:'已拦截读取家庭记录的请求',daily:'已连接家庭守护服务',fault:'毫米波传感器离线',repair:'设备重新上线，自检通过',verified:'家人已核实并结束提醒',greeted:'妈妈回应了早安问候',takeRisk:'家人正在核实转账'});
function scenario(scene){
 const s={...seed(false),scene};
 const preset={
  morning:['notified','07:18','timeout'],ok:['done','07:11','reply','safe'],
  co:['notified','08:30','alarm'],scam:['notified','10:23','risk'],suspicious:['notified','10:20','suspicious'],
  gas:['notified','08:30','gas'],smoke:['notified','08:30','smoke'],
  block:['done','14:05','block','blocked'],daily:['daily','06:55','daily'],
  fault:['fault','09:12','fault']
 }[scene];
 const [phase,time,event,outcome]=preset;
 if(!['morning','ok'].includes(scene))s.trail=[];
 s.trail.push([time,event]);
 return {...s,phase,outcome,urgent:!!Care14.alarm(s)};
}
function personal(s,r){
 if(r==='neighbor')return neighbor(s);
 if(s.phase==='phone15'&&!s.urgent)return r==='elder'?['王奶奶，您还好吗？','',button('help','我需要帮助','risk8')]:['小安在尝试联系妈妈','正在模拟电话确认，暂时无需操作。',''];
 const old=r==='elder',help=button('help','我需要帮助','risk8');
 if(s.phase==='done'){
  const text={
   blocked:['不认识的人不能查看您的记录。','小安拦下了一条可疑指令','家里的记录没有被分享。'],
   repaired:['设备连好了。','设备已恢复连接','毫米波传感器自检通过了。'],
   verified:['家人核实过了，谢谢您。',s.scene==='suspicious'?'可疑来电已核实':'转账情况已核实','这次提醒已结束。'],
   greeted:['早上好，祝您今天心情好！','妈妈回应了小安','今天早上 06:52 烧了水。']
  }[s.outcome];
  if(text)return old?[text[0],'',help]:[text[1],text[2],''];
 }else if(!s.urgent&&s.phase==='daily'){
  return old?['王奶奶，小安在这儿陪您。','',help]:['目前没有待处理提醒','想妈妈了，就给她打个电话吧。',''];
 }else if(!s.urgent&&s.phase==='fault'){
  if(s.speakerFault)return old?['这次问安暂停了。','小安稍后再来。',help]:['这次问安未完成',s.backend15?.reason||'请查看联动详情。',button('repair','返回日常')];
  return old?['屋里的感应器断开了，已提醒家人。','',help]:['家里的感应器离线了','暂时看不到房间里的活动。请检查电源和网络。',primary('repair','模拟设备恢复')];
 }else if(Care14.alarm(s)){
  if(old)return [Care14.alarm(s)+'报警！请立即到安全处求助。','', ''];
  const [, ,controls]=child(s);
  return ['家里的'+Care14.alarm(s)+'报警器响了',s.answer?'电话已接通，请确认妈妈已离开危险区域。':s.missed?'还没接通，请尽快联系紧急救援。':'请立即联系妈妈和紧急救援，切勿让邻居入户。',controls];
 }else if(Care14.risk(s)&&!s.urgent){
  const call=s.scene==='suspicious';
  if(old)return [s.answer?'家人正在核实，先别转钱。':Care14.warning(s.scene),'',help];
  const title=s.answer?'已联系妈妈，请核实情况':call?'妈妈遇到可疑来电':'有人催妈妈转账';
  const hint=s.answer?'请和妈妈一起通过官方渠道核实。':s.missed?'还没接通，请再联系妈妈。':call?'请直接打给妈妈，提醒她别转钱、别说验证码。':'请打给妈妈，问清情况再决定。';
  const controls=s.answer?primary('verified','已核实，结束提醒'):primary('dial',s.missed?'再打一次':'打给妈妈')+button('call','已联系上妈妈');
  return [title,hint,controls+button('help','发现紧急情况','warn8')];
 }
 return old?elder(s):child(s);
}
const roleNames={elder:'老人端',child:'子女端',neighbor:'协助端'};
function board(s,mascot,tone){
 let [label,signal,reason,decision]=scenes[s.scene];
 if(s.phase==='ask'){label=s.noPlug?'主动问候':'晨间问候';reason=s.roomProof||(s.noPlug?'雷达未见活动':'平时烧水的时间到了');decision='先问问王奶奶，等她回答'}
 if(s.urgent&&!Care14.alarm(s)&&s.phase!=='done'){label='紧急求助';reason='收到紧急情况报告';decision='立即提醒家人核实'}
 const last=s.trail.at(-1),ended=s.phase==='done';
 const focus=['requested','accepted','arrived'].includes(s.visit)&&!s.answer&&!ended?'neighbor':['ask','daily'].includes(s.phase)?'elder':'child';
 const title=personal(s,focus)[0];
 const catalog=Object.entries(scenes).map(([id,[name]],i)=>`<button data-act="scene-${id}" aria-pressed="${id===s.scene}"><span>${String(i+1).padStart(2,'0')}</span>${name}</button>`).join('');
 const cards=Object.entries(roleNames).map(([r,n])=>`<div class="peek8"><button data-go="${r}"><b>${n} →</b><span>${personal(s,r)[0]}</span></button><a target="_blank" rel="noopener" aria-label="新窗口打开${n}" href="#${r==='child'?r:P.path(r,s)}">新窗口打开 ↗</a></div>`).join('');
 let device=s.outcome==='repaired'?'毫米波传感器 · 已上线':signal;
 if(ended){
  reason=describe(last);
  decision=s.outcome==='repaired'?'设备自检通过，恢复守护':s.outcome==='blocked'?'没有分享家庭数据':'本次提醒已结束';
 }else if(s.urgent&&!Care14.alarm(s)){
  device='紧急提醒 · 等待核实';reason=describe(last);decision='由家属核实处理结果';
 }else if(s.answer){reason=describe(last);decision='请家人核实当前情况'}
 else if(s.visit!=='none'){reason=describe(last);decision=personal(s,'child')[1]}
 else if(s.phase==='ask'){device='语音终端 · 等待本人回答'}
 if(s.scene==='morning'&&s.outcome==='safe')label=s.noPlug?'本次问安已结束':'晨间问安已结束';
 return `<div class="desk8"><div class="menu8"><h2>切换场景</h2><div>${catalog}</div><button class="roomStart82" data-act="new">体验晨间问候 →</button><button class="roomStart82" data-act="request">体验邻里协助 →</button></div>
 <div class="result8"><section class="box8" data-tone="${tone}"><div class="body8"><div class="copy8" aria-live="polite">
 <div class="meta8">${label} · ${last[0]}　${ended?'已结束':s.urgent?'紧急':s.phase==='fault'?'待检查':s.phase==='daily'?'日常陪伴':s.phase==='ask'?'等待回应':'跟进中'}</div>
 <h1>${title}</h1><p>${describe(last)}</p>
 ${ended?button('scene-'+s.scene,'再演示一次'):switchTo(focus,'进入'+roleNames[focus])}</div><div class="art8">${mascot}</div></div></section>
 <div class="peeks8">${cards}</div>
 <div class="log8"><strong>小安的判断 · 本地模拟</strong><p>${device}</p><p>${reason} → ${decision}</p></div></div></div>`;
}
function neighbor(s){
 if(s.other&&s.previous)return ['本次协助已结束',s.previous+'。谢谢你的关心。',''];
 const v=s.visit,ended=s.phase==='done',sent=!!results[v];
 if(v==='none')return ['暂无协助请求','需要帮忙时，你会在这里看到消息。',''];
 if(v==='cancelled')return ['家人已取消协助','这次不用过去了，谢谢您的关心。',''];
 if(ended)return ['这次协助已结束','家人已经确认了结果。谢谢你关心王奶奶。',''];
 if(v==='declined')return ['已告诉家人你不方便','家人可以再联系其他亲友。谢谢你的回复。',''];
 if(sent)return ['已把情况告诉家人',results[v]+'。'+(v==='danger'?'家人已收到紧急提醒。':'谢谢你来帮忙，接下来由家人确认。'),''];
 if(v==='requested')return ['能帮忙看看王奶奶吗？',s.urgent?'王奶奶正在求助，家人想请你上门看看。':'家人暂时联系不上她，想请你到门口敲敲门。',primary('accept','我去看看')+button('decline','暂时不方便')];
 if(v==='accepted')return ['谢谢你愿意去看看','家人知道你要过去了。到了王奶奶家门口，请告诉他们一声。',primary('arrive','我到门口了')+button('decline','临时去不了')];
 return ['王奶奶现在怎么样？','请选择你在现场看到的情况。',Object.entries(results).map(([id,t])=>button(id,t,id==='danger'?'risk8':id==='well'?'good8':'')).join('')];
}
function elder(s){
 const seen={requested:'家人正在请邻居帮忙。',accepted:'邻居正在赶来。',arrived:'邻居到了，正在门口。',well:'邻居已经给家人报信了。',danger:'家人已收到紧急提醒。',door:'邻居来敲门了。',contact:'家人知道您需要联系。'};
 let msg=s.phase==='ask'?'王奶奶，早上好！今天睡得怎么样？':seen[s.visit]||(s.phase==='follow'?'家人正在跟进。':'小安已经提醒家人了。');
 if(s.urgent&&s.trail.at(-1)[1]==='help')msg='求助已显示在子女端。';
 if(s.urgent&&s.trail.at(-1)[1]==='dangerChild')msg='家人正在跟进。';
 if(s.answer&&!s.urgent)msg='已把您的回答告诉家人了。';
 if(s.phase==='done'&&Care14.alarm(s))return [s.outcome==='transfer'?'专业人员已接手。':'家人已处理这次报警。','',button('help','我需要帮助','risk8')];
 if(s.phase==='done')msg=s.outcome==='safe'?'谢谢您，已确认您平安。':s.outcome==='transfer'?'家人已确认有人来帮您了。':'家人已经处理了这次求助。';
 const canHelp=!s.urgent||s.phase==='done';
 return [P.label(P.current(s),msg),'',(canHelp?button('help','我需要帮助','risk8'):'')];
}
function child(s){
 const v=s.visit;

 if(s.phase==='done'&&Care14.alarm(s)&&s.outcome==='handled')return ['家人已处理这次报警','这次提醒已经结束。',''];
 if(s.phase==='done')return [s.outcome==='safe'?'已确认妈妈平安':s.outcome==='transfer'?'专业人员已接手':'家人已处理这次求助','这次提醒已经结束。',''];
 if(s.phase==='ask')return ['小安正在问候妈妈','小安会先问候妈妈，需要时再提醒你。',''];
 const reviewed=s.answer||v==='well';
 let title=({requested:'正在等邻居回复',accepted:'邻居答应去看看了',declined:'邻居暂时去不了',arrived:'邻居到门口了',well:'邻居见到妈妈了',door:'邻居敲门，没人回应',contact:'邻居请你再联系妈妈',danger:'邻居发现紧急情况'})[v]||(s.missed?'妈妈没接电话':'今早还没确认妈妈的情况');
 let tip=({requested:'邻居还没回复，你也可以再打给妈妈。',accepted:'等邻居到达后，再问问妈妈的情况。',arrived:'正在等邻居的现场反馈。',well:'邻居说妈妈情况正常。请你核实后再结束提醒。',declined:'可以请其他人帮忙。',door:'还没确认妈妈的情况，可以请其他亲友帮忙。',contact:'请再给妈妈打个电话，问问她需要什么帮助。'})[v]||'请先给妈妈打个电话。';

 if(v==='requested')tip='已发出请求，对方回复后这里会更新。';
 if(v==='cancelled')tip='已取消上门协助，请继续联系妈妈。';
 if(s.answer){title=s.trail.at(-1)[1]==='call'?'电话接通了':'已收到妈妈的回应';tip='请确认妈妈现在的情况。'}
 if(s.phase==='follow'&&v==='none'&&!s.answer&&!s.missed&&!s.urgent){title='你正在跟进妈妈的提醒';tip='先打给妈妈，联系不上再请人帮忙。'}
 if(s.community15&&!s.answer&&v==='none'){title='妈妈还没回应';tip='请尽快回拨，或请附近的亲友上门核实。'}
 if(s.urgent){title=v==='danger'?'邻居发现紧急情况':s.trail.some(x=>x[1]==='dangerChild')?'家人报告了紧急情况':'妈妈正在求助';if(v==='danger'||v==='none'||s.answer)tip='请马上联系家人，确认现场情况。'}
 let controls='';
 if(!s.answer)controls+=button('dial',s.missed?'再打一次':'打给妈妈',reviewed&&!s.urgent?'':'main8');
 if(s.phase==='notified')controls+=button('take','我来跟进');
 if(['none','cancelled'].includes(v)&&!s.answer&&!s.urgent&&!Care14.alarm(s))controls+=primary('invite','请人帮忙');
 if(['declined','door','contact','requested'].includes(v)&&!s.answer)controls+=button('backup','改请其他人',v==='requested'?'':'main8');
 if(['requested','accepted','arrived'].includes(v))controls+=button('cancelVisit','取消上门协助');
 if(!s.urgent&&reviewed)controls+=primary('safe','确认妈妈平安');
 if(!s.urgent)controls+=button('help','发现紧急情况','warn8');
 if(s.urgent)controls+=button('transfer','专业人员已接手')+button('handled','已核实并处理');
 return [P.label(P.current(s),title),P.label(P.current(s),tip),controls];
}
function track(s){
 const steps=['收到请求','答应上门','已到达','反馈情况'];
 const n=s.visit==='requested'?0:s.visit==='accepted'?1:s.visit==='arrived'?2:3;
 if(['none','declined','cancelled'].includes(s.visit)||s.phase==='done'&&!results[s.visit])return '';
 return '<ol class="steps8">'+steps.map((label,k)=>`<li class="${k<=n?'reached8':''}" ${k===n?'aria-current="step"':''}><b>${k<n?'✓':k+1}</b>${label}</li>`).join('')+'</ol>';
}
function guide(s,r){
 if(Care14.alarm(s)&&r==='child')return switchTo('home','返回演示台');
 if(r==='neighbor'&&s.visit==='none')return switchTo('home','返回演示台');
 if(s.phase==='daily')return r==='elder'?switchTo('home','返回演示台'):switchTo('elder','去老人端回应');
 if((s.other||s.visit==='cancelled')&&r==='neighbor')return switchTo('home','返回演示台');
 if(s.phase==='done'&&r==='elder')return switchTo('home','返回演示台');
 if(s.phase==='done')return r==='child'?switchTo('home','返回演示台'):switchTo('child','查看家人确认结果');
 if(s.phase==='ask')return r==='elder'?switchTo('home','查看问安进度'):switchTo('elder','去老人端体验问安');

 if(['accepted','arrived','requested'].includes(s.visit)&&!s.answer&&r!=='neighbor')return switchTo('neighbor','查看协助端');
 if(r!=='child')return switchTo('child','查看子女端');
 return switchTo('elder','查看老人端');
}
function render(){
 document.querySelector('#family11')?.remove();
 Talk84.reset();
 Family84.endSession();
 const r=role(),s=P.project(state,r),done=s.phase==='done',emergency=s.urgent&&!done;
 const [title,tip,actions]=r==='home'?[]:personal(s,r);

 const family=r==='child'&&!P.valid(location.hash.split('/')[1]);
 const chatting=r==='neighbor'||r==='child'&&!family;
 $('#view8').classList.toggle('home84',family);
 $('#view8').classList.toggle('chatting82',chatting);
 $('.r-shell').classList.toggle('wide8',r!=='elder');
 const labels={home:'评委端',elder:'小安陪伴',neighbor:'协助 · '+P.name(P.selected(s)),child:'妈妈的近况'};
 const visibleAlert=r!=='neighbor'||!['none','declined','cancelled'].includes(s.visit);
 $('#reset8').textContent='恢复日常';
 document.title=labels[r]+' · 百家安';
 document.querySelectorAll('[data-role]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.role===r)));
 const back=chatting&&r==='child'&&s.room.cases.some(x=>!x.end)&&P.selected(s)!==P.current(s)?'<button class="back83" data-go="child/'+P.current(s)+'">回到与'+whoName(s)+'的协助 →</button>':'';
 const log=!back&&r==='child'&&s.phase!=='ask'?'<details class="log8"><summary>事情经过 · 模拟时间</summary>'+s.trail.slice().reverse().map(row=>`<div><span>${row[0]}</span>${describe(row)}</div>`).join('')+'</details>':'';
 const replay=r==='elder';
 const mascot=replay?Xiaoan.slot('elder').replace('aria-haspopup="dialog"','id="read8"'):'<div class="xa" data-xa="main"><span class="xa-stage"><span class="xa-figure"></span></span></div>';
 const tone=!visibleAlert?'calm':emergency?'danger':s.phase==='fault'?'offline':done||s.phase==='daily'?'safe':'wait';
 $('#view8').innerHTML=r==='home'?board(s,mascot,tone):`<div class="side82">${back}<section class="box8 ${r}" data-tone="${tone}">
 <div class="body8"><div class="copy8"><div class="meta8">${labels[r]}${emergency&&visibleAlert?' · 紧急提醒':''}</div>
 <h1>${title}</h1>${tip?'<p>'+tip+'</p>':''}</div><div class="art8">${mascot}${replay?'<small>点小安，再听一遍</small>':''}</div></div>
 ${r==='neighbor'?track(s):''}${r==='child'&&s.visit==='requested'&&!done?'<p id="wait83" hidden></p>':''}<div class="buttons8">${back?"":actions}</div></section>
 ${log}<div class="guide8"><span>体验操作</span><div>${guide(s,r)}</div></div></div>${chatting?Room82.panel(s,r):''}`;
 if(family||r==='elder')Family84.mount(r,s,describe,ask);
 if(back){
  $('.box8 .meta8').textContent='本次协助联系人 · '+whoName(s);
  $('#wait83')?.remove();$('.guide8').remove();
 }
 if(chatting&&r==='child')$('.side82').insertAdjacentHTML('afterbegin','<a href="#child" class="return84">‹ 回到妈妈的主页</a>');
 if(chatting){Room82.mount(()=>state,r,sendText,names);Room82.updateHistory(s,r)}
 Xiaoan.set({enabled:visibleAlert,missing:visibleAlert&&s.phase==='fault'&&!s.urgent,confirmed:done&&s.outcome==='safe',alert:!visibleAlert||done||['fault','daily'].includes(s.phase)?null:{status:emergency?'EMERGENCY_TRIGGERED':s.phase==='ask'||Care14.risk(s)?'WAITING_ELDER_REPLY':'WAITING_CHILD_CONFIRM'}});
 Spring.render(r,s,labels[r],family);
 Day.view(r,s,family,describe,(action,words)=>commit(action,s.rev,r,'',words),ask);
 Navigation12.finish(r,s);
 if(onStage)document.body.classList.toggle('sub13',r==='child'&&!family);
 window.Call13?.mount(r,s);
 window.Week14?.mount(r,s);

 updateWait();
 if(volatile)$('#message').textContent='浏览器无法保存进度，请在当前页面切换角色。';
}
function updateWait(){
 const el=$('#wait83');
 if(el&&P.timed(state)){el.hidden=false;el.textContent=whoName(state)+' 已有一分钟没回复，可以改请其他人。'}
}
setInterval(updateWait,3000);
function apply(s,id,who,person){
 if(id==='speakerFault15')return {...scenario('fault'),speakerFault:true,trail:[['','speakerFault15']]};
 if(id==='invite'){
  if(s.room.cases.some(x=>!x.end))s.trail.push([s.trail.at(-1)[0],'handoff',P.current(s)]);
  s.contact=person;s.backup='';
 }
 if(id==='voiceCall'||id==='voicePay'){
  const next=scenario(id==='voiceCall'?'suspicious':'scam');
  const duringCheck=s.phase==='ask';
  const time=duringCheck?s.trail.at(-1)[0]:new Date().toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',hour12:false});
  next.trail=[...(duringCheck?s.trail:[]),[time,id]];
  return next;
 }
 if(id.startsWith('scene-'))return scenario(id.slice(6));
 if(['verified','repair','greeted'].includes(id)){s.phase='done';s.outcome=id==='repair'?'repaired':id}
 if(id==='new'||id==='request'||id==='radar11'||id==='remote11')return {...seed(id==='request'),noPlug:id==='radar11'};
 if(id==='help'&&['done','daily','fault'].includes(s.phase)){const old=s.scene;s=seed(false);s.scene=['morning','ok'].includes(old)?'morning':'daily';s.trail=[]}
 if(id==='phone15')s.phase='phone15';
 if(id==='community15'){s.community15=true;s.phase='follow'}
 if(id==='timeout'&&!['ask','phone15'].includes(s.phase))return s;
 if(id==='timeout'){s.phase='notified'}
 if(id==='help'){s.sos12=true;s.urgent=true;s.phase='notified';s.answer=false}
 if(id==='reply'&&s.scene==='morning'&&!s.urgent){s.phase='done';s.outcome='safe'}
 else if(['reply','call'].includes(id)){s.answer=true;s.phase='follow'}
 if(['take','miss','retry','invite','backup'].includes(id))s.phase='follow';
 if(['miss','retry'].includes(id))s.missed=true;
 const visits={cancelVisit:'cancelled',invite:'requested',accept:'accepted',decline:'declined',arrive:'arrived',well:'well',danger:'danger',contact:'contact',door:'door'};
 if(visits[id])s.visit=visits[id];
 if(id==='danger'){s.urgent=true;s.answer=false}

 if(['safe','handled','transfer'].includes(id)){s.phase='done';s.outcome=id}
 const [h,m]=(s.trail.at(-1)?.[0]||'07:09').split(':').map(Number);
 const minutes=h*60+m+({timeout:3,accept:2,arrive:11,well:0,door:0,danger:0,contact:0,safe:0}[id]??1);
 const stamp=id==='help'&&s.trail.length===0?new Date().toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'}):String(Math.floor(minutes/60)%24).padStart(2,'0')+':'+String(minutes%60).padStart(2,'0');
 s.trail.push([stamp,id==='help'&&who==='child'?'dangerChild':id,visits[id]?P.current(s):null]);
 s.rev=uid();return s;
}
names.speakerFault15='本次问安未完成，未按失联处理';
names.phone15='小安未收到回应，开始模拟电话确认';
names.community15='仍未收到回应，提醒家人安排进一步协助';
names.phone11='模拟呼叫妈妈，未接听';
names.cancelVisit='家属取消上门协助';
names.dangerChild='家人报告紧急情况';
function closePrompt(){dialog.close();$('#choices').replaceChildren();$('#choices').onclick=null}
function sync(){
 if(!state)return;
 const next=get();
 if(!next)return;
 if(next.rev===state.rev){
  if(next.room.messages.length!==state.room.messages.length){state=next;Room82.refresh(state,role())}
  return;
 }
 const changed=next.scene!==state.scene;state=next;const picker=$('#people83');
 if(picker.open){
  if(picker.dataset.invite==='true')picker.close();
  else if(role()==='child')P.list(next,false);
 }
 closePrompt();Xiaoan.stop();render();if(role()==='neighbor'&&!Room82.active(state)){$('#message').textContent='';return}
 if(changed)window.scrollTo(0,0);$('#message').textContent=onStage?'':changed?'已同步新场景':'已同步最新进展';
}
async function sendText(text,draft){
 const r=role(),rev=state.rev,person=P.selected(state),target=Room82.scope(state,r);
 if(!['child','neighbor'].includes(r)||!text.trim()||text.length>500)return;
 const update=()=>{
  const latest=get()||structuredClone(state);
  if(role()!==r||P.selected(latest)!==person||rev!==latest.rev||target!==Room82.scope(latest,r)){
   sync();$('#message').textContent='协助进度已变，消息未发送，请核对后重发。';return;
  }
  Room82.message(latest,r,text);save(latest);
  Room82.refresh(state,r);
  if(draft)Room82.sent(state,r,draft,text);
  $('#message').textContent=volatile?'浏览器无法保存进度，仅当前页可用。':'';
 };
 if(navigator.locks&&!volatile)await navigator.locks.request(key,update);else update();
}
// The local record is only a projection of operations acknowledged by the service.
let received=null,live=false;
function announce15(note){
 const el=$('#message');el.textContent=note;
 if(onStage)window.parent.postMessage({topic:'alert15',note},location.origin);
}
function locked15(fn){return navigator.locks&&!volatile?navigator.locks.request(key,fn):fn()}
async function accept15(data){
 if(received?.run===data.run&&received.seq>data.seq)return;
 received=data;live=true;
 if(onStage)window.parent.postMessage({topic:'link15',data},location.origin);
 await locked15(()=>{
  let next=get()||state;
  const same=next?.run15===data.run;
  if(same&&next.step15>=data.rev){if(state)sync();else{state=next;render()}return}
  if(!same)next=Room82.evolve(null,scenario('daily'),'init');
  const cursor=same?next.step15:0;
  for(const row of data.steps){
    if(row.rev<=cursor)continue;
    const id=row.id;
    const fresh=apply(structuredClone(next),id,row.who,row.person);
    if(fresh.trail.length)fresh.trail.at(-1)[0]=row.at;
    const action=['remote11','radar11'].includes(id)?'new':id;
    next=Room82.evolve(next,fresh,action,row.who,names);
    next.rev=data.run+'-'+row.rev;
    next.run15=data.run;next.step15=row.rev;
    if(same)window.Week14?.track(id,next);
  }
  next.backend15={level:data.level,status:data.status,source:data.source,deadline:data.deadline,speaker:data.speech,case:data.case};
  next.roomProof=next.noPlug?data.signals.proof||'':'';
  if(next.speakerFault)next.backend15.reason=data.signals.speaker;
  save(next);closePrompt();Xiaoan.stop();render();
 });
}
async function watch15(){
 let after=null,arrival=0;
 for(;;){
   try{
     const qs=after?'?seq='+after.seq+'&run='+after.run:'';
     const res=await fetch('/link/state'+qs,{signal:AbortSignal.timeout(22000)});
     if(!res.ok)throw Error();
     const data=await res.json();
     await accept15(data);
     if(role()==='elder'&&state?.phase==='ask'&&data.speech){
       const hint=document.querySelector('.elder .copy8 p');
       const tips={prepare:'小安准备问候您。',play:'等小安说完，直接回答就好。',listen:'小安在听，您直接说就好。',decode:'听到了，请稍等。',silent:'暂时没听到，点小安再说一次。',unclear:'没有听清，点小安再说一次。'};
       if(hint&&tips[data.signals.voice])hint.textContent=tips[data.signals.voice];
     }
     if(after&&data.signals.arrived>arrival&&Date.now()-data.signals.arrived<5000&&role()==='elder'&&['done','daily'].includes(state?.phase))Talk84.welcome?.();
     arrival=data.signals.arrived;after=data;
   }catch{
     live=false;after=null;
     announce15('后端连接中断，正在重连');
     await new Promise(done=>setTimeout(done,1600));
   }
 }
}
async function commit(id,rev,who,person='',reply=''){
 const route=location.hash,urgent=['help','danger','scene-co','scene-gas','scene-smoke'].includes(id);
 if(writing&&!urgent)return;
 if(!received||(!live&&!urgent))return announce15('请等待后端连接，操作尚未提交');
 const latest=get()||state;
 if(!urgent&&(latest.rev!==rev||who!==role())){sync();announce15('进度已更新，请核对后再操作');return}
 if(who==='neighbor')person=P.selected(latest);
 if(!urgent)writing=true;
 try{
   const res=await fetch('/link/step',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({id,who,person,reply,rev:latest.step15,run:latest.run15}),signal:AbortSignal.timeout(['new','remote11','radar11'].includes(id)&&received.speech?105000:15000)});
   const data=await res.json();
   if(!res.ok){announce15(data.message||'后端未确认');return false}
   await accept15(data);
   if(route===location.hash){
    if(['new','radar11'].includes(id)&&who==='home')location.hash='elder';
    if(id==='invite'&&who==='child'&&state.visit==='requested')location.hash='child/'+P.current(state);
    if(id.startsWith('scene-'))window.scrollTo(0,0);
   }
   return true;
 }catch{announce15('未收到后端确认，请检查服务');return false}
 finally{if(!urgent)writing=false}
}
function ask(id){
 if(!state)return;
 const rev=state.rev,who=role();
 let title=names[id]||'从哪里开始？',desc='此操作仅用于本地体验。',choices=primary(id,'确认');
 if(id==='invite'||id==='backup')return P.list(state,true,person=>commit('invite',rev,who,person));
 if(id==='call'&&!Room82.active(state)){title='已经联系上妈妈了吗？';desc='接通后还需要核实妈妈的情况。';choices=primary(id,'已联系上')}
 else if(id==='call'){title='已经联系上妈妈了吗？';desc='会告诉李阿姨你已联系上妈妈，协助仍在进行。';choices=primary(id,'告诉李阿姨');}
 else if(id==='cancelVisit'){title='取消这次上门协助？';desc='李阿姨会收到消息。妈妈的提醒仍需你继续跟进。';choices=primary(id,'通知李阿姨');}
 else if(id==='reset'&&who==='home'&&state.phase==='daily')return commit('remote11',rev,who);
 else if(id==='reset'||id==='new'){
  title='恢复日常守护？';desc='这会结束当前联调，三个页面一起更新。';choices=primary('scene-daily','恢复日常');
 }else if(id==='dial'){
  title='这次电话接通了吗？';desc='选择模拟通话结果，不会拨打真实电话。';choices=primary('call','接通了')+button(state.missed?'retry':'miss','无人接听');
 }else if(results[id]){title='确认反馈给家人？';desc=results[id]+'。提交后将同步到子女端。';choices=primary(id,'发送反馈')}
 else if(['safe','handled','transfer','verified'].includes(id)){title='结束这次提醒？';desc='请确认已核实家人情况：'+names[id]+'。';choices=primary(id,'确认并结束')}
 else if(id==='help'){title=who==='elder'?'需要家人帮忙吗？':'确认发现紧急情况？';desc='模拟紧急求助，提醒将直接显示在子女端。';choices=primary(id,'确认求助')}
 else if(id==='decline'){title='暂时不方便上门吗？';desc='家人会收到回复，可以改请其他亲友协助。'}
 else if(id==='reply'){title='您现在平安吗？';desc='您的回答会同步给家人。';choices=primary(id,'确认并告诉家人')}
 else return commit(id,rev,who);
 desc=desc.replaceAll('李阿姨',whoName(state));choices=choices.replaceAll('李阿姨',whoName(state));
 $('#prompt').textContent=title;$('#explain').textContent=desc;$('#choices').innerHTML=choices;
 $('#choices').onclick=e=>{const b=e.target.closest('button');if(b)commit(b.dataset.act,rev,who)};
 dialog.showModal();
}
$('#reset8').onclick=()=>ask('reset');$('#cancel8').onclick=closePrompt;
$('#separate').onclick=()=>window.open(location.href,'_blank','noopener');
$('.r-shell').onclick=e=>{
 const b=e.target.closest('button');if(!b)return;
 if(b.hasAttribute('data-pick'))return P.list(state,false);
 if(b.dataset.act==='request'&&role()==='home'){commit('request',state.rev,'home').then(()=>{if(state.visit==='requested')location.hash='neighbor/li'});return}
 if(b.dataset.act==='help'&&role()==='elder')return commit('help',state.rev,'elder');
 if(['new','radar11','remote11'].includes(b.dataset.act)&&role()==='home')return commit(b.dataset.act,state.rev,'home');
 if(b.dataset.act)ask(b.dataset.act);
 if(b.dataset.role||b.dataset.go){const dest=b.dataset.role||b.dataset.go;location.hash=dest==='child'?'child':P.path(dest,state)}
};
window.addEventListener('hashchange',()=>{if(!state)return;$('#archive82').close();$('#people83').close();closePrompt();Xiaoan.stop();$('#message').textContent='';render();window.scrollTo(0,0)});
window.addEventListener('storage',e=>{if(e.key===key)sync()});
window.addEventListener('pageshow',sync);
watch15();
})();
