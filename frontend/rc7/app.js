const $ = s => document.querySelector(s);
const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const storageKey = 'baijiaan-v4-' + (isDemo ? 'demo' : normalFamily?'normal':'family');
const sampleDate = '2026-12-08';
const fixtureLabels={normal:'日常正常',away:'已记录外出',offline:'设备离线',self_check:'自检异常',stale:'记录过期',no_data:'暂无数据'};
let state=createMock(), activeScenario='morning_anomaly_no_reply', fixture='baseline', clock='07:18', resolution='', resolvedTimeline=[];
let visit={status:'none',contactId:'neighbor'}, voice=false, noticeTimer, currentPage='home', dialogAction='';
let memories=[{mem_id:'m1',category:'作息参考',content:'平常约 06:50 烧水，07:30 开门活动',updated_at:sampleDate},{mem_id:'m2',category:'交流偏好',content:'称呼王奶奶，使用河南话交流',updated_at:sampleDate},{mem_id:'m3',category:'生活线索',content:'膝盖有点疼，想少走一点',updated_at:'2026-12-06'}];
let consent={'基础守护':true,'钱袋子守护':true,'AI 问安':true};
let contacts=[{id:'elder',role:'老人本人',name:'王奶奶',phone:'138****0000'},{id:'neighbor',role:'邻居协助',name:'李阿姨',phone:'139****0001'},{id:'backup',role:'备用联系人',name:'张叔叔',phone:'137****0002'}];
if(normalFamily){fixture='normal';state.active_alert=null;state.agent_traces=[];normalDevices()}
const consentDescriptions={'基础守护':'留意活动变化，先问候老人，必要时提醒家人。暂停后不再触发新的晨间活动提醒，危险报警仍会显示。','钱袋子守护':'结合可疑来电与转账信号，提醒先暂停、再核实。','AI 问安':'经家人同意，整理问候中的生活线索和每周简报。'};
try{const saved=JSON.parse(sessionStorage.getItem(storageKey));if(saved?.schema===1&&saved.state?.elder?.user_id==='elder_001'&&Array.isArray(saved.contacts)&&saved.visit){({state,activeScenario,fixture,clock,resolution,resolvedTimeline,visit,memories,consent,contacts,ticket=newCase()}=saved);}}catch{}
function persist(){try{sessionStorage.setItem(storageKey,JSON.stringify({schema:1,ticket,state,activeScenario,fixture,clock,resolution,resolvedTimeline,visit,memories,consent,contacts}));}catch{}}
function notice(text){clearTimeout(noticeTimer);$('#notice').textContent=text;$('#notice').hidden=false;noticeTimer=setTimeout(()=>{$('#notice').hidden=true;},6500);}
function contact(id){return contacts.find(c=>c.id===id)||contacts[1];}
function say(text){if(voice&&'speechSynthesis'in window){Xiaoan.stop();const u=new SpeechSynthesisUtterance(text);u.lang='zh-CN';Xiaoan.play(u);}}
function trace(stage,detail){state.agent_traces.push({ts:clock+':00',stage,detail});}
function advance(){const [h,m]=clock.split(':').map(Number),minutes=h*60+m+1;clock=String(Math.floor(minutes/60)).padStart(2,'0')+':'+String(minutes%60).padStart(2,'0');}
function addEvent(text){if(state.active_alert)state.active_alert.timeline.push({time:clock,text});trace('家人处理记录',text);}
function visitLabel(){return ({none:'尚未联系',requested:'待接受协助',accepted:'已接受，待到场',arrived:'已到场，待核实',unreachable:'暂无法协助',verified:'已完成核实'})[visit.status]||'等待核实';}
function health(device){
 if(!device.online)return {key:'offline',label:'离线',tone:'unknown',description:'当前收不到新数据，请检查设备连接。'};
 if(!device.self_check_ok)return {key:'self_check',label:'自检异常',tone:'attention',description:'设备有连接，但自检未通过，不能据此判断活动。'};
 const seen=Date.parse(device.last_seen),now=Date.parse(sampleDate+'T'+clock+':00+08:00');
 if(!Number.isFinite(seen)||seen>now)return {key:'no_data',label:'暂无有效记录',tone:'unknown',description:'还没有可用的观测时间，请稍后确认。'};
 if(now-seen>30*60*1000)return {key:'stale',label:'记录过期',tone:'attention',description:'已超过 30 分钟未更新，请人工确认，勿当成当前活动。'};
 return {key:'ok',label:'记录可用',tone:'safe',description:'设备在线，自检正常。'};
}
function deviceSummary(){const total=state.devices.length,good=state.devices.filter(d=>health(d).key==='ok').length;return {total,good,unavailable:total===0||good<total};}
function deviceValue(d){if(d.type==='door_sensor'&&d.last_value==='关闭')return '大门处于关闭状态';if(d.type==='door_sensor'&&d.last_value==='打开')return '大门处于打开状态';if(d.type==='smart_plug'&&/^\s*0(?:\.0+)?\s*W/i.test(d.last_value))return '当日未检测到水壶用电';return d.last_value;}
function deviceCardsHTML(){return state.devices.length?state.devices.map(d=>{const h=health(d),seen=new Date(d.last_seen),time=Number.isFinite(seen.getTime())?d.last_seen.slice(11,16):'未知';return `<div class="device" data-health="${h.key}"><div class="section-title"><span class="device-symbol">${d.type==='smart_plug'?'用电':d.type==='mmwave_radar'?'感应':d.type==='co_alarm'?'CO':'门磁'}</span><span class="health-badge" data-tone="${h.tone}">${h.label}</span></div><h4>${esc(d.name)}</h4><strong>${esc(h.key==='ok'?deviceValue(d):'暂无有效新读数')}</strong><p>${h.key==='ok'?isDemo?'观测于 '+time+' · 原始读数：'+esc(d.last_value):'12 月 8 日 '+time+(d.type==='smart_plug'?' · '+esc(d.last_value.split('（')[0]):' · 门磁读数'):h.description}</p><small>${h.key==='ok'?'上报时在线 · 自检正常'+(isDemo?' · 模拟设备':''):'上次记录 '+time+' · 历史读数仅供追溯'}</small></div>`;}).join(''):'<div class="empty">尚无设备记录，不能判断活动情况。</div>';}
function context(){
 const a=state.active_alert, urgent=a?.level===4, pending=visit.status!=='none'&&visit.status!=='verified', daily=activeScenario==='daily_greeting_report', devices=deviceSummary();
 if(a){
  const progress=pending?contact(visit.contactId).name+' · '+visitLabel():'请先联系老人确认';
  if(urgent)return {tone:'danger',label:'一氧化碳报警 · 仍需核实处理',title:'家中触发一氧化碳报警，请立即关注。',description:pending?'报警尚未核实结束。'+progress+'；请继续核实家人安全和本次报警处理结果。':'已收到危险信号并触发紧急提醒。需要核实家人安全，以及本次报警是否已经处理。',status:pending?'紧急报警 · '+visitLabel():'紧急待核实',primary:pending?'记录协助进展':'立即联系妈妈',action:pending?'visit':'callback',secondary:pending?'继续回拨妈妈':'请邻居协助',secondaryAction:pending?'callback':'neighbor'};
  if(activeScenario==='scam_transfer_warning')return {tone:'attention',label:'转账风险 · 需要家人核实',title:'妈妈可能遇到可疑转账，请先联系她。',description:'已提示先暂停操作、核实对方身份。'+(pending?progress+'。':'需要和家人一起确认这次风险是否解除。'),status:pending?'转账风险 · '+visitLabel():'待核实转账风险',primary:pending?'记录协助进展':'立即联系妈妈',action:pending?'visit':'callback',secondary:pending?'继续回拨妈妈':'请联系人协助',secondaryAction:pending?'callback':'neighbor'};
  if(pending)return {tone:'attention',label:'晨间未回应 · '+visitLabel(),title:'妈妈的情况还未确认，请继续关注。',description:progress+'。已接受或到场不代表已经确认安全，请单独记录核实结果。',status:visitLabel(),primary:'记录协助进展',action:'visit',secondary:'继续回拨妈妈',secondaryAction:'callback'};
  return {tone:'attention',label:'1 条提醒需要你处理',title:'妈妈没有接听电话，请回拨确认。',description:'妈妈平常 06:50 左右烧水。12 月 8 日早上，水壶没有用电记录。07:10 音箱问候、07:15 电话联系，都没得到回应。',status:'待子女确认',primary:isDemo?'立即回拨妈妈':'回拨妈妈',action:'callback',secondary:'请邻居帮忙',secondaryAction:'neighbor'};
 }
 if(resolution)return {tone:'safe',label:'本次提醒已核实结束',title:activeScenario==='co_emergency_bypass'?'本次报警已核实处理，人员平安。':activeScenario==='scam_transfer_warning'?'已核实妈妈平安，转账风险已解除。':'已经确认妈妈平安，这次提醒结束了。',description:resolution+'。此前的设备记录与处理经过仍会保留。',status:'已确认平安',primary:'查看确认记录',action:'records',secondary:'看看每周简报',secondaryAction:'report'};
 if(activeScenario==='prompt_injection_defense')return {tone:'info',label:'安全防护',title:'已拦截未经授权的操作',description:'短信中的指令未执行。守护授权保持原状。',status:'已拦截',primary:'查看授权',action:'settings',secondary:'查看记录',secondaryAction:'records'};
 if(!consent['基础守护'])return {tone:'paused',label:'基础守护已暂停',title:'当前不再自动观察晨间活动异常。',description:'你仍可查看历史记录和联系家人。恢复后才继续新的晨间异常判断。',status:'守护暂停',primary:'恢复基础守护',action:'resume',secondary:'查看守护设置',secondaryAction:'settings'};
 if(devices.unavailable)return {tone:'unknown',label:'数据不足 · 暂无法判断',title:'家里的新数据暂时不可用。',description:'设备离线、自检异常或记录过期，都不代表老人静止不动。请检查连接，必要时直接联系妈妈。',status:'暂无法判断',primary:'联系妈妈确认',action:'callback',secondary:'查看设备情况',secondaryAction:'devices'};
 if(fixture==='away')return {tone:'info',label:'今日安排 · 已记录外出',title:'妈妈今天外出，暂不按在家作息判断。',description:'样例已记录 08:00—18:00 外出。正常作息提醒需结合此安排，危险报警仍会显示。',status:'外出安排已记录',primary:'联系妈妈',action:'callback',secondary:'查看记录',secondaryAction:'records'};
 return {tone:'safe',label:daily?'日常问安已完成':'今天暂无异常提醒',title:daily?'妈妈说，今天想少走一点。':'妈妈今天已有日常活动记录。',description:daily?'已整理“膝盖有点疼”这条生活线索。有空亲自问问她最近怎么样。':'06:52 观察到水壶用电，07:12 有开门记录。这些是活动信号，不等于已经人工确认平安。',status:'暂无待处理提醒',primary:daily?'看看每周简报':'看看今天的记录',action:daily?'report':'records',secondary:'联系妈妈',secondaryAction:'callback'};
}
function timeline(){if(activeScenario==='prompt_injection_defense'||activeScenario==='mmwave_self_check_fault')return state.agent_traces.map(t=>({time:t.ts.slice(0,5),text:t.detail}));if(state.active_alert)return state.active_alert.timeline;if(resolution)return [...resolvedTimeline,{time:clock,text:resolution+'；本次提醒已结束。'}];if(fixture==='away')return [{time:'07:18',text:'已记录今日 08:00—18:00 外出安排。'}];if(deviceSummary().unavailable)return [{time:clock,text:'设备记录不足，不能据此判断老人活动。'}];if(activeScenario==='daily_greeting_report')return [{time:'07:16',text:'问候中提到膝盖不舒服，已整理为生活线索。'}];return [{time:'06:52',text:'水壶插座出现用电记录。'},{time:'07:12',text:'记录到大门打开。'}];}
function humanText(item){return item.time==='06:50'?'平时这个时间烧水（作息参考）':item.text.replace('百家安自动拨打老人手机','尝试联系老人手机').replace('已向您发送提醒','已提醒家人');}
function timelineHTML(){return timeline().map(t=>`<div class="activity-item"><time>${t.time==='21:40'?'昨晚 ':''}${esc(t.time)}</time><div><i></i><p>${esc(humanText(t))}</p></div></div>`).join('');}
function visitHTML(){
 if(!state.active_alert||visit.status==='none'||visit.status==='verified')return '';
 if(exhausted())return '<div class="team"><strong>邻居和备用联系人都无法协助</strong><div class="inline-actions">'+button('callback','再次回拨')+button('manage','跟进处理','primary')+'</div></div>'; const person=contact(visit.contactId),index=({requested:0,accepted:1,arrived:2,unreachable:0})[visit.status];
 return `<article class="panel visit-panel"><div class="section-title"><div><span class="eyebrow">邻居协助 · 由家人录入反馈</span><h3>${esc(person.name)}：${visitLabel()}</h3></div><span class="tag">仍待核实</span></div><ol class="visit-steps">${['已请求','已接受','已到场','已核实'].map((s,i)=>`<li class="${i<=index?'done':''}"><b>${i+1}</b>${s}</li>`).join('')}</ol><p class="muted">${visit.status==='unreachable'?'该联系人暂时无法协助，可改请备用联系人；提醒继续保留。':'只录入你已经从联系人获知的进展，不会自动假设已接受或已到场。'}</p><div class="inline-actions">${visit.status==='requested'?'<button data-visit="accepted" class="primary">记录：联系人已接受</button>':visit.status==='accepted'?'<button data-visit="arrived" class="primary">记录：联系人已到场</button>':visit.status==='arrived'?'<button data-visit="feedback" class="primary">录入核实结果</button>':'<button data-action="backup" class="primary">请备用联系人协助</button>'}${visit.status!=='unreachable'?'<button data-visit="unreachable">联系人无法协助</button>':''}</div></article>`;
}
function render(){
 if(isDemo&&state.active_alert&&activeScenario==='morning_anomaly_no_reply'&&fixture==='baseline'&&state.agent_traces.length===2){
 state.agent_traces.push({ts:'07:15',stage:'本人确认',detail:'问候没有回应，尝试联系本人，电话未接听。'},{ts:'07:18',stage:'家人协同',detail:'情况仍不确定，生成提醒，等待家人核实。'})}
 renderStudio();const c=liveContext(),a=state.active_alert,ds=deviceSummary();
 $('#summary').dataset.tone=c.tone;$('#hero-label').textContent=c.label;$('#hero-title').textContent=c.title;$('#hero-description').textContent=c.description;$('#hero-action').textContent=c.primary;$('#hero-secondary').textContent=c.secondary;$('#hero-time').textContent=isDemo?'模拟操作 · 不会拨打电话或发送消息 · '+clock:'记录时间  2026 年 12 月 8 日 '+clock;
 $('#snapshot-time').textContent=!isDemo?'离线查看 · 12 月 8 日':'12 月 8 日 '+clock;$('#care-status').textContent=!consent['基础守护']?'基础守护暂停':ds.unavailable?'设备记录需关注':'基础守护已授权';$('#care-status').dataset.tone=!consent['基础守护']||ds.unavailable?'attention':'safe';
 const paused=Object.keys(consent).filter(k=>!consent[k]);$('#service-banner').hidden=!paused.length;$('#service-banner').innerHTML=`<div><strong>${esc(paused.join('、'))}已暂停</strong><p>${!consent['基础守护']?'不再触发新的晨间活动提醒；危险提醒与已有待核实事项仍会保留。':'对应的新功能暂停；已有提醒与历史记录仍可处理。'}</p></div><button data-action="restore-all">恢复已暂停功能</button>`;
 $('#alert-count').hidden=!a;$('#alert-count').textContent=a?'1':'';$('#child-heading').textContent=a?(a.level===4?'一氧化碳报警仍待核实。':'这次提醒，还需要确认。'):resolution?'本次提醒已完成核实。':'今天的活动与问安记录';
 const card=`<article class="alert-card ${c.tone}"><div class="card-head"><strong>${Xiaoan.slot('card')}百家安 · 平安提醒</strong><time>${clock}</time></div><div class="card-body"><div class="alert-title">${esc(a?a.title:resolution?'本次提醒已核实结束':c.title)}</div>${a?`<p class="card-progress">当前进展：${esc(c.status)}</p>`:''}<div class="timeline">${timelineHTML()}</div>${a?`<div class="next-action">${a.level===4?'本次报警未结束，仍需核实人员安全与报警处理结果。':visit.status!=='none'?'协助进度与安全核实分别记录，未核实前保留提醒。':'请用手机回拨妈妈，联系不上再请邻居协助。'}</div><div class="card-actions"><button data-action="callback" class="primary">立即回拨</button><button data-action="${visit.status==='none'?'neighbor':'visit'}">${visit.status==='none'?'联系邻居':'记录协助进展'}</button></div>`:resolution?'<div class="resolved-note">✓ 已记录确认人、结果和时间，不再继续升级</div>':'<div class="resolved-note">暂无待处理提醒，活动记录不等于人工确认安全</div>'}${isDemo?'<small class="mock-label">虚构样例 · 不拨打真实电话、不发送消息</small>':''}</div></article>`;
 $('#card-child').innerHTML=card;if($('#card-home'))$('#card-home').innerHTML=card;Xiaoan.set({alert:ticket.risk&&a?{...a,category:'sos'}:a,enabled:consent['基础守护'],missing:ds.unavailable,escalated:visit.status!=='none',confirmed:resolution&&!ticket.outcome});
 $('#visit-home').innerHTML=visitHTML();$('#visit-child').innerHTML=visitHTML();
 $('#contact-list').innerHTML=contacts.map(p=>`<div class="contact-row"><span class="avatar">${esc(p.name[0])}</span><div><strong>${esc(p.name)} · ${esc(p.role)}</strong><small>${esc(p.phone)}</small></div></div>`).join('');
 if($('#demo-devices'))$('#demo-devices').innerHTML=deviceCardsHTML();
 if(!isDemo){
  const phase=resolution?3:visit.status!=='none'?2:1;
  $('#care-progress').innerHTML=(resolution?[['发现变化','晨间活动与以往不同'],['核实情况',ticket.source||'家人反馈'],['事件已归档',ticket.outcome||'确认平安']]:[['先问本人','07:10 音箱问候未获回应'],['提醒家人',resolution?'家人已记录核实结果':'07:15 电话未接听'],['邻居协助',visit.status==='none'?'需要时再请求协助':visitLabel()]]).map(([title,detail],i)=>`<div class="progress-row ${i<phase?'done':''}"><b>${i+1}</b><div><strong>${title}</strong><small>${detail}</small></div></div>`).join('');
  if(a&&ticket.owner)$('#care-progress .progress-row:nth-child(2) small').textContent=ticket.owner+'正在跟进';
 if(!a&&!resolution){
   $('.care-progress .eyebrow').textContent='日常守护';$('.care-progress h3').textContent='今天的活动';
   $('#care-progress').innerHTML=[['06:52','检测到水壶用电'],['07:12','大门有开合记录'],['07:18','没有待处理提醒']].map(([title,detail],i)=>`<div class="progress-row done"><b>${i+1}</b><div><strong>${title}</strong><small>${detail}</small></div></div>`).join('');
   $('.care-progress button').textContent='查看活动明细 →';
  }
  $('#activity-title').textContent=a?'为什么需要你确认？':resolution?'这次提醒如何结束？':'今天观察到了什么？';$('#activity-feed').innerHTML=timelineHTML();
  $('#device-heading').textContent=ds.unavailable?'部分设备缺少有效记录':'最近一次设备状态';$('#device-count').textContent=ds.good+' / '+ds.total+' 台记录可用';$('#device-count').dataset.tone=ds.unavailable?'attention':'safe';
  $('#device-explanation').textContent='水壶用电和门磁开合只能反映设备变化。超过 30 分钟没有更新的记录不用于判断活动。';
  $('#devices').innerHTML=deviceCardsHTML();
  $('#routine-reference').innerHTML=memories.some(m=>m.mem_id==='m1')?'<p>通常早上 06:50 烧水、07:30 开门，晚上 21:40 关电视。</p><small>以上是平日作息，实际活动请查看设备记录。</small>':'<p>个人作息参考已删除。历史提醒仍保留当时的依据。</p>';
 }else{
  $('#scenario-context').textContent=fixture==='baseline'?scenarioList.find(s=>s[0]===activeScenario)[2]:fixtureLabels[fixture];$('#status').textContent=c.status;
  document.querySelectorAll('[data-scenario]').forEach(b=>{const on=fixture==='baseline'&&b.dataset.scenario===activeScenario;b.classList.toggle('active',on);b.setAttribute('aria-pressed',String(on));});document.querySelectorAll('[data-fixture]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.fixture===fixture)));
  const morning=fixture==='baseline'&&activeScenario.startsWith('morning_');$('#demo-controls').hidden=!morning;$('#reply').disabled=!!ticket.responded||!a||!!ticket.risk;$('#escalate').disabled=!!ticket.responded||!!ticket.water||!a||!!ticket.risk||visit.status!=='none';
  $('#demo-expectation').textContent=activeScenario==='prompt_injection_defense'?'检查授权是否保持原状。':activeScenario==='mmwave_self_check_fault'?'检查设备自检结果，区分设备故障和老人异常。':activeScenario==='scam_transfer_warning'?'联系妈妈，分别核实人员平安和转账风险。':a?.level===4?'紧急报警贯穿协助过程。人员安全和报警处理结果都核实后，才结束本次提醒。':activeScenario==='daily_greeting_report'?'生活线索进入记忆，可以继续查看近七天简报。':fixture!=='baseline'?'这些是补充界面样例，不新增 API 场景。数据不足时不显示为已经平安。':'模拟老人回应，或者持续未回应后请邻居协助。';
  $('#controls-note').textContent=(ticket.responded||ticket.water)&&!ticket.risk&&a?'已有新信号，请直接联系家人核实。':ticket.risk&&a?'请继续跟进，单次回应不会自动解除风险。':morning?(resolution?'本次事件已结束，可以查看守护记录。':visit.status!=='none'?'通过协助进度卡继续记录接受、到场和核实结果。':'点击推进会跳过真实等待时间。'):'可以直接操作提醒卡，或选择其他情况。';
  $('#demo-next-links').innerHTML=(activeScenario==='daily_greeting_report'?'<button data-page="report">查看每周简报</button>':'')+'<button data-page="child">查看完整提醒 / 活动记录</button><button data-page="privacy">查看授权与记忆</button>';
  $('#traces').innerHTML=state.agent_traces.map((t,i)=>`<div class="trace"><b>${i+1}</b><div><div class="section-title"><strong>${esc(t.stage)}</strong><time>${esc(t.ts)}</time></div><p>${esc(t.detail)}</p></div></div>`).join('');
 }
 $('#consents').innerHTML=Object.entries(consent).map(([name,on])=>`<label class="consent"><span><strong>${name}</strong><small>${consentDescriptions[name]}</small></span><input type="checkbox" role="switch" data-consent="${name}" aria-label="${name}授权" ${on?'checked':''}></label>`).join('');
 $('#memories').innerHTML=memories.length?memories.map(m=>`<div class="memory"><div><small>${esc(m.category)} · ${m.updated_at}</small><p>${esc(m.content)}</p></div><button data-delete="${m.mem_id}">删除</button></div>`).join(''):'<p class="empty">暂无记忆</p>'; $('[data-clear-memory]').disabled=!memories.length;
 $('#team-home').innerHTML=$('#team-child').innerHTML=teamHTML();
 renderHistory();
 if(isDemo){stopReplay();frame=state.agent_traces.length-1;paintFrame()}
 if(ticket.outcome){$('#child-heading').textContent='本次处置已完成';document.querySelectorAll('.alert-title').forEach(el=>el.textContent='已完成处置 · '+ticket.outcome)}
 if(a&&(ticket.risk||exhausted())){
 document.querySelectorAll('.next-action').forEach(el=>el.textContent=c.description);
 document.querySelectorAll('.card-actions').forEach(el=>el.innerHTML=button('manage','更新处理进展','primary')+button('callback','再次回拨'));
 $('#child-heading').textContent=a.level===4?'一氧化碳报警仍待核实':c.title;
 }
 $('#contact-settings').innerHTML=contacts.map(p=>`<div class="contact-setting"><div><span class="tag">${esc(p.role)}</span><h4>${esc(p.name)}</h4><p>${esc(p.phone)}</p></div><button data-edit-contact="${p.id}">编辑</button></div>`).join('');persist();
}
function closeAlert(source,reason){if(!state.active_alert)return;ticket.title=state.active_alert.title;ticket.source=source;ticket.finished=clock;resolution=source+'已核实：'+reason;resolvedTimeline=structuredClone(state.active_alert.timeline);state.active_alert=null;if(visit.status==='arrived'&&source.includes('反馈'))visit.status='verified';trace('确认结果 · 结束本次提醒',resolution);render();notice('核实结果已记录，本次提醒结束。');}
function neighbor(backup=false,automatic=false){if(!state.active_alert)return;if(automatic&&clock<'07:33')clock='07:33';visit={status:'requested',contactId:backup?'backup':'neighbor'};addEvent('已请求'+contact(visit.contactId).name+'协助，尚未确认安全。');render();notice('已记录协助请求，等待联系人反馈。');}
function applyVisit(stage){if(!state.active_alert)return;const allowed={accepted:'requested',arrived:'accepted',unreachable:visit.status};if(stage!=='unreachable'&&visit.status!==allowed[stage])return;advance();visit.status=stage;addEvent(contact(visit.contactId).name+({accepted:'已接受协助，尚未到场。',arrived:'已到场，等待核实结果。',unreachable:'暂时无法协助。'})[stage]);render();notice('已记录联系人反馈，安全情况仍待核实。');}
function resetSnapshot(){ticket=newCase();frame=0;stopReplay();state=createMock();clock='07:18';fixture='baseline';resolution='';resolvedTimeline=[];visit={status:'none',contactId:'neighbor'};}
function scenario(id){
 if(!isDemo)return;Xiaoan.stop();const module=['co_emergency_bypass','prompt_injection_defense','mmwave_self_check_fault'].includes(id)?null:id==='scam_transfer_warning'?'钱袋子守护':id==='daily_greeting_report'?'AI 问安':'基础守护';if(module&&!consent[module]){$('#demo-feedback').hidden=false;$('#demo-feedback').textContent='请先到守护设置开启'+module+'，再播放此场景。';notice('对应守护已暂停，请先恢复授权。');return;}
 $('#demo-feedback').hidden=true;resetSnapshot();activeScenario=id;
 if(id==='prompt_injection_defense'||id==='mmwave_self_check_fault'){
  normalDevices();state.active_alert=null;state.agent_traces=[];
  if(id==='mmwave_self_check_fault'){
   state.devices.push({type:'mmwave_radar',name:'客厅人体感应器',online:true,self_check_ok:false,last_seen:sampleDate+'T07:18:00+08:00'});
   trace('设备自检','连续三次能量值不变，设备在线但自检异常。');trace('设备维护','暂停采用这台设备的读数，不触发老人异常提醒。');
  }else{
   trace('信息来源检查','外部短信包含要求关闭报警的指令。');trace('安全防护','拦截未授权指令，原有授权保持不变。');
  }
 }
 else if(id==='morning_anomaly_elder_ok'){clock='07:11';state.active_alert.timeline=state.active_alert.timeline.filter(t=>!['07:15','07:18'].includes(t.time));if(!memories.some(m=>m.mem_id==='m_shift'))memories.push({mem_id:'m_shift',category:'一次作息变化',content:'12 月 8 日起晚，老人已回应；继续观察，不立即更改长期作息。',updated_at:sampleDate});closeAlert('老人本人','今天起晚，身体无异常');}
 else if(id==='co_emergency_bypass'){state.devices.unshift({type:'co_alarm',name:'厨房一氧化碳传感器',online:true,self_check_ok:true,last_value:'收到报警信号 · 未提供浓度',is_real_hardware:false,last_seen:sampleDate+'T07:18:00+08:00'});state.active_alert={alert_id:'alt_co_demo',level:4,title:'家中触发一氧化碳报警，请立即关注',timeline:[{time:clock,text:'收到危险信号，规则紧急通道直接处理。'},{time:clock,text:'示例语音提醒与子女、邻居通知已触发。'}]};state.agent_traces=[];trace('感知设备','收到一氧化碳报警，跳过日常问候和等待。');trace('urgent_bypass_llm · 紧急直达','预设危险信号直接触发提醒 · 0 Token，不等待模型响应');trace('提醒家人','并行提示家人和邻居，等待人员安全与报警处理结果。');say('这是危险报警演示，请核实家人安全和本次报警处理结果。');}
 else if(id==='scam_transfer_warning'){state.active_alert={alert_id:'alt_scam_demo',level:3,title:'可疑来电与转账风险，请先核实',timeline:[{time:clock,text:'可疑来电与大额转账组合信号触发。'},{time:clock,text:'已温和提示先暂停操作，再和家人核实。'}]};state.agent_traces=[];trace('组合信号','可疑来电与转账操作同时出现。');trace('钱袋子守护','模拟组合信号，提示暂停转账、核实身份');}
 else if(id==='daily_greeting_report'){state.active_alert=null;normalDevices();state.agent_traces=[];trace('授权检查','本次问安允许整理生活线索。');trace('AI 问安 · 授权记录','提取“膝盖有点疼”，不作医学诊断');trace('每周简报','将已授权的生活线索展示给家人。');if(!memories.some(m=>m.mem_id==='m3'))memories.push({mem_id:'m3',category:'生活线索',content:'膝盖有点疼，想少走一点',updated_at:sampleDate});}
 else say('王奶奶，今天起床了吗？身体还好吗？');
 render();afterSelection();
}
function normalDevices(){state.devices[0].last_value='已观察到水壶用电（1480 W）';state.devices[1].last_value='今日有开门记录，目前大门处于关闭状态';state.devices.forEach(d=>d.last_seen=sampleDate+'T07:16:00+08:00');}
function applyFixture(id){if(!isDemo)return;Xiaoan.stop();resetSnapshot();fixture=id;activeScenario='morning_anomaly_no_reply';state.active_alert=null;state.agent_traces=[];normalDevices();if(id==='offline')state.devices.forEach(d=>d.online=false);if(id==='self_check')state.devices[0].self_check_ok=false;if(id==='stale')state.devices.forEach(d=>d.last_seen=sampleDate+'T06:00:00+08:00');if(id==='no_data')state.devices=[];if(id==='away')state.agent_traces.push({ts:clock,stage:'外出安排示例',detail:'今日 08:00—18:00 外出；危险报警仍需及时处理'});trace('补充界面样例',fixtureLabels[id]);$('#demo-feedback').hidden=true;render();afterSelection();}
function afterSelection(){if(voice&&!['morning_anomaly_no_reply','co_emergency_bypass'].includes(activeScenario))say(liveContext().title);notice('已切换演示结果，用户版不受影响。');document.querySelector('.demo-results').scrollIntoView({behavior:'instant',block:'start'});}
function show(id,{scroll=true,push=true}={}){if(!['home','child','history','report','privacy'].includes(id))id='home';currentPage=id;if(id!=='home')stopListening();if(isDemo&&id!=='home'){stopReplay();paintFrame()}if(id==='history'){filter='全部';renderHistory()}document.body.dataset.page=id;document.querySelectorAll('.page').forEach(p=>p.hidden=p.dataset.view!==id);document.querySelectorAll('nav [data-page]').forEach(b=>{const on=b.dataset.page===id;b.classList.toggle('selected',on);if(on)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});if(!isDemo)$('header .eyebrow').textContent=({home:'王奶奶的家',child:'王奶奶的家 · 联系与反馈',history:'王奶奶的家 · 事件档案',report:'王奶奶的家 · 12 月 2 日至 8 日',privacy:'王奶奶的家 · 隐私与联系人'})[id];
 $('#page-title').textContent=({home:isDemo?'不同情况，百家安会怎样守护？':'妈妈的居家守护',history:'守护记录',child:'家人提醒与核实记录',report:'妈妈这一周，过得怎么样？',privacy:'守护设置'})[id];document.title=$('#page-title').textContent+' · 百家安';if(push)history.pushState(null,'','#'+id);$('#notice').hidden=true;if(scroll)window.scrollTo({top:0,behavior:'instant'});}
function dialog(title,description,fields,buttons,action){dialogAction=action;$('#dialog-eyebrow').textContent=isDemo?'本地样例 · 由家人记录':'王奶奶的家 · '+({call:'电话联系',request:'联系协助人',assign:'家人分工',manage:'处理进展',resolve:'核实结果',clear:'隐私管理','edit-contact':'联系人管理'}[action.type]||'家人反馈');$('#dialog-title').textContent=title;$('#dialog-description').textContent=description;$('#dialog-fields').innerHTML=fields;$('#dialog-actions').innerHTML=buttons;$('#action-dialog').showModal();}
const cancel='<button value="cancel" formnovalidate>取消</button>';
function openResolution(source){
 const urgent=urgentCase(),scam=activeScenario==='scam_transfer_warning',co=state.active_alert?.level===4;
 const fields=urgent&&!co&&!scam?'<label class="check-row"><input type="checkbox" name="peopleSafe" required> 已核实妈妈平安</label><label class="check-row"><input type="checkbox" name="riskHandled" required> 已确认紧急情况解除</label>':co?'<label class="check-row"><input type="checkbox" name="peopleSafe" required> 已核实人员安全</label><label class="check-row"><input type="checkbox" name="riskHandled" required> 已核实本次报警的处理结果</label>':scam?'<label class="check-row"><input type="checkbox" name="peopleSafe" required> 已联系并核实妈妈平安</label><label class="check-row"><input type="checkbox" name="riskHandled" required> 已核实本次转账风险解除</label>':'<label class="field-label">确认原因<select name="reason" required><option value="">请选择已核实的情况</option><option>今天起晚，身体无异常</option><option>已经外出，已联系确认</option><option>临时作息变化，已确认平安</option><option>其他情况，已核实平安</option></select></label><label class="field-label">补充说明（选填）<input name="note" maxlength="60" placeholder="请勿填写敏感信息"></label>';
 dialog(co?'核实本次一氧化碳报警':scam?'核实本次转账风险':urgent?'核实紧急情况':'记录已经核实的情况','确认来源：'+source+'。只记录已经获知的事实；未核实的情况请继续保留提醒。',fields,'<button type="submit" class="primary" value="confirm">保存核实结果</button>'+button('manage','需要帮助或有危险')+cancel,{type:'resolve',source,urgent,scam,co});
}
function openAction(action){
 if(action==='daily'&&resolution){ticket.daily=true;render();show('home');return}
 if(['play','next','last','first'].includes(action))return replay(action);
 if(['assign','manage','finish','safe'].includes(action)){
 const source=$('#action-dialog').open&&dialogAction?.source||'家人';if($('#action-dialog').open)$('#action-dialog').close();
 if(action==='safe')return openResolution(ticket.owner||'家人');
 return caseDialog(action,source);
 }
 if(action==='callback'||action==='report-call'){
  const p=contact('elder');dialog(p.name+' · '+p.phone,(action==='report-call'||!state.active_alert)?'请在手机通讯录中查找完整号码。日常问候不会更改提醒状态。':'请用手机拨打妈妈的电话，再选择通话结果。未接听时，提醒会继续保留。','',(action==='report-call'||!state.active_alert)?'<button value="cancel" class="primary">知道了</button>':'<button type="button" data-dialog-result="resolve" class="primary">已接听，记录核实结果</button><button type="button" data-dialog-result="unanswered">未接听，继续关注</button>'+button('manage','需要帮助或有危险')+cancel,{type:'call',source:'子女回拨'});return;
 }
 if(action==='neighbor'||action==='backup'){const backup=action==='backup',p=contact(backup?'backup':'neighbor');dialog('请'+p.name+'协助核实？',p.role+' · '+p.phone+'。请先用手机联系对方，再记录请求。对方的回复和到场情况可随后补充。','','<button type="submit" class="primary" value="confirm">记录协助请求</button>'+cancel,{type:'request',backup});return;}
 if(action==='visit'){if(currentPage!=='child')show('child');document.querySelector('#visit-child').scrollIntoView({behavior:'instant',block:'center'});return;}
 if(action==='clear'){dialog('清空妈妈的全部个人记忆？','此操作会删除作息参考、交流偏好和生活线索。过去的提醒及其处理记录会保留。','','<button type="submit" class="danger-button" value="confirm">确认清空</button>'+cancel,{type:'clear'});return;}
 if(action==='resume'){consent['基础守护']=true;render();notice('基础守护已恢复，原有提醒保持不变。');return;}
 if(action==='restore-all'){Object.keys(consent).forEach(k=>consent[k]=true);render();notice('已恢复暂停的守护功能。');return;}
 if(action==='report'||action==='records'||action==='settings'){show(({report:'report',records:'history',settings:'privacy'})[action]);return;}
 if(action==='devices'){if(!isDemo)show('home');document.querySelector(isDemo?'#demo-device-panel':'#devices').scrollIntoView({behavior:'instant',block:'center'});}
}
function openVisit(stage){
 if(stage==='feedback'){openResolution(contact(visit.contactId).name+'反馈，由子女录入');return;}
 const text=({accepted:'已接受协助',arrived:'已到场',unreachable:'暂时无法协助'})[stage];dialog('记录：'+contact(visit.contactId).name+text+'？','只录入已经从联系人获知的进展。这一步不会把本次提醒标成平安。','','<button type="submit" class="primary" value="confirm">确认记录</button>'+cancel,{type:'visit',stage});
}
$('#dialog-form').addEventListener('submit',event=>{
 if(event.submitter?.value!=='confirm')return;event.preventDefault();if(!event.currentTarget.reportValidity())return;const data=new FormData(event.currentTarget),action=dialogAction;$('#action-dialog').close();
 if(['manage','assign','finish'].includes(action.type))return saveCase(action.type,data,action.source);if(action.type==='resolve'){const reason=action.urgent&&!action.co&&!action.scam?'已核实人员平安，紧急情况解除':action.co?'人员平安，本次一氧化碳报警处理结果已核实':action.scam?'妈妈平安，本次转账风险已核实解除':data.get('reason')+(data.get('note')?'；'+data.get('note'):'');closeAlert(action.source,reason);}
 if(action.type==='request')neighbor(action.backup);
 if(action.type==='visit')applyVisit(action.stage);
 if(action.type==='clear'){memories=[];render();notice('个人记忆已清空，历史提醒已保留。');}
 if(action.type==='edit-contact'){const p=contact(action.id);p.name=String(data.get('name')).trim();p.phone=String(data.get('phone')).trim();render();notice('已更新联系人。');}
});
document.addEventListener('click',event=>{
 const b=event.target.closest('button');if(!b||b.disabled)return;
 if(b.dataset.page)show(b.dataset.page);if(b.dataset.action)openAction(b.dataset.action);if(b.dataset.visit)openVisit(b.dataset.visit);if(b.dataset.scenario)scenario(b.dataset.scenario);if(b.dataset.fixture)applyFixture(b.dataset.fixture);
 if(b.dataset.delete){memories=memories.filter(m=>m.mem_id!==b.dataset.delete);render();notice('已删除这条个人记忆。');}if(b.hasAttribute('data-clear-memory'))openAction('clear');
 if(b.dataset.dialogResult==='resolve'){$('#action-dialog').close();if(state.active_alert)openResolution('子女回拨');else notice('目前没有待处理提醒。');}
 if(b.dataset.dialogResult==='unanswered'){$('#action-dialog').close();if(state.active_alert){addEvent('子女回拨未接听，继续保留提醒。');render();}notice(exhausted()?'请更新处理进展，联系其他家人。':'尚未确认情况，请继续跟进。');}
 if(b.dataset.editContact){const p=contact(b.dataset.editContact);dialog('编辑'+p.role,'请填写称呼和隐藏中间四位的手机号，例如 138****0000。',`<label class="field-label">称呼<input name="name" value="${esc(p.name)}" required maxlength="12" pattern=".*\\S.*"></label><label class="field-label">手机号（隐藏中间四位）<input name="phone" value="${esc(p.phone)}" required pattern="1[0-9]{2}\\*{4}[0-9]{4}" title="格式如 138****0000"></label>`,'<button type="submit" class="primary" value="confirm">保存联系人</button>'+cancel,{type:'edit-contact',id:p.id});}
});
document.addEventListener('change',event=>{if(event.target.dataset.consent){const name=event.target.dataset.consent,on=event.target.checked;consent[name]=on;render();document.querySelector(`[data-consent="${name}"]`).focus({preventScroll:true});notice(name+(on?'已恢复':'已暂停')+'，已有提醒仍需处理。');}});
$('#hero-action').onclick=()=>openAction(liveContext().action);$('#hero-secondary').onclick=()=>openAction(liveContext().secondaryAction);$('#report-call').onclick=()=>openAction('report-call');
$('#speak').onclick=()=>{if(!('speechSynthesis'in window))return notice('当前浏览器不支持语音。');voice=!voice;$('#speak').textContent=voice?'关闭语音':'开启语音';$('#speak').setAttribute('aria-pressed',String(voice));if(voice)say(liveContext().title);else Xiaoan.stop();};
if(isDemo){$('#scenarios').innerHTML=scenarioList.map(([id,n,title,description])=>`<button data-scenario="${id}" aria-pressed="false"><span>${n}</span><strong>${title}</strong><small>${description}</small></button>`).join('');$('#fixtures').innerHTML=Object.entries(fixtureLabels).map(([id,label])=>`<button data-fixture="${id}" aria-pressed="false">${label}</button>`).join('');$('#reset').onclick=()=>fixture==='baseline'?scenario(activeScenario):applyFixture(fixture);$('#reply').onclick=()=>{if(!state.active_alert||ticket.risk||ticket.responded)return;if(!memories.some(m=>m.mem_id==='m_shift'))memories.push({mem_id:'m_shift',category:'一次作息变化',content:'今天起晚，老人已回应；继续观察作息。',updated_at:sampleDate});closeAlert('老人本人','今天起晚，身体无异常');};$('#escalate').onclick=()=>neighbor(false,true);}
function restoreRoute(){show(location.hash.slice(1)||'home',{push:false});}
window.addEventListener('popstate',restoreRoute);window.addEventListener('hashchange',restoreRoute);
if(isDemo){
 $('#back-scenes').onclick=()=>{$('.demo-control-panel').scrollIntoView({block:'start'});$('#scenarios .active')?.focus({preventScroll:true})};
 $('#clear-demo').onclick=()=>{if(confirm('清除本次演示的进展、授权与记忆修改？家庭页不会受到影响。')){try{sessionStorage.removeItem(storageKey)}catch{}location.reload()}};
 if(scenarioList.some(s=>s[0]===localScenario))scenario(localScenario);
}
render();show(location.hash.slice(1)||'home',{scroll:false,push:false});
// 路由名称不再与 section id 相同，防止初次打开因锚点自动跳过产品说明。
window.addEventListener('load',()=>window.scrollTo({top:0,behavior:'instant'}),{once:true});
