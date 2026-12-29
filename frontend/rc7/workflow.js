// 事件的附加字段仅用于本地交互，不改变 API 的快照结构。
function newCase(){return {owner:'',risk:'',step:'',outcome:'',finished:'',source:''}}
let ticket=newCase(),filter='全部',replayTimer,frame=0;
const historyRows=[
 {date:'12.06',time:'07:12',title:'晨间活动延迟',result:'老人本人确认起晚，身体无异常',owner:'老人本人',events:[['07:10','未观察到平常的水壶用电，音箱发起问候。'],['07:12','妈妈回应今天起晚了。已结束提醒，保留原有作息参考。']]},
 {date:'12.04',time:'16:20',title:'可疑转账提醒',result:'与本人核实，未转账，风险已解除',owner:'儿子',events:[['16:20','可疑来电与转账操作同时出现，提醒家人核实。'],['16:26','儿子回拨，确认本人平安，已停止转账。']]},
 {date:'12.02',time:'08:10',title:'门磁连接中断',result:'恢复连接，自检通过',owner:'系统',events:[['08:10','暂停使用门磁读数判断活动。'],['08:25','收到新读数，自检通过，恢复观察。']]}
];
const exhausted=()=>visit.status==='unreachable'&&visit.contactId==='backup';
const urgentCase=()=>ticket.risk==='紧急情况'||state.active_alert?.level===4;
function liveContext(){
 const c=context(),a=state.active_alert;
 if(a&&!ticket.risk&&!exhausted()&&(ticket.water||ticket.responded))return {...c,label:'出现新信息 · 待核实',title:ticket.responded?'已收到妈妈的回应，请核实情况。':'水壶出现用电记录，请继续确认。',description:ticket.water?'插座功率为 1520 W。设备变化不能代替本人安全确认。':'已保留回应原文，尚未确认平安。',status:'待家人核实'};
 if(!a&&ticket.daily&&consent['基础守护']&&!deviceSummary().unavailable)return {...c,tone:'info',label:'日常守护中',title:'已保存的提醒均已处理',description:'最近一次事件已归档。设备状态和历史处理结果可在下方查看。',primary:'查看守护记录',action:'records',secondary:'联系妈妈',secondaryAction:'callback'};
 if(!a&&ticket.outcome)return {...c,tone:'info',title:'本次协助已结束，处理结果已归档。',label:'已完成处置',status:'已完成处置',primary:'查看事件记录',secondary:isDemo?'查看简报':'返回日常守护',secondaryAction:isDemo?'report':'daily'};
 if(!a)return resolution&&!isDemo?{...c,secondary:'返回日常守护',secondaryAction:'daily'}:c;
 if(ticket.risk||exhausted()){
  const urgent=urgentCase(),risk=urgent?'紧急处理中':exhausted()?'两位联系人均无法协助':'需要家人帮助';
  return {...c,tone:urgent?'danger':'attention',label:risk,status:risk,
   title:a.level===4?c.title:activeScenario==='scam_transfer_warning'?'转账风险尚未解除，请跟进。':urgent?'妈妈遇到紧急情况，请立即跟进。':exhausted()?'两位联系人都无法到场，请家人接手。':'妈妈需要帮助，请跟进处理。',
   description:(ticket.owner?ticket.owner+'负责跟进。':'请明确由谁跟进。')+(ticket.step||'尚未核实最终结果。')+(exhausted()?' 邻居和备用联系人均无法协助。':''),
   primary:'更新处理进展',action:'manage',secondary:'再次回拨妈妈',secondaryAction:'callback'};
 }
 return c;
}
const button=(action,text,cls='')=>`<button type="button" data-action="${action}" class="${cls}">${text}</button>`;
function teamHTML(){
 if(!state.active_alert)return '';
 return `<div class="team" data-urgent="${urgentCase()}"><div><strong>${ticket.owner?'当前负责人 · '+esc(ticket.owner):'待确认负责人'}</strong><small>${esc(ticket.step||'回拨后请记录结果，方便下次继续跟进。')}</small></div><div class="inline-actions">${button('assign',ticket.owner?'转交家人':'我来处理')}${button('manage',urgentCase()?'紧急处理':'需要帮助 / 紧急情况',urgentCase()?'danger-button':'')}</div></div>`;
}
function caseDialog(action,source='家人'){
 if(!state.active_alert)return;
 const save='<button class="primary" value="confirm">保存记录</button>'+cancel;
 const choose=(name,label,items,selected='')=>`<label class="field-label">${label}<select required name="${name}"><option value="">请选择</option>${items.map(x=>`<option ${x===selected?'selected':''}>${esc(x)}</option>`).join('')}</select></label>`;
 const owner=choose('owner','由谁负责跟进',['女儿（我）','儿子'],ticket.owner||'女儿（我）');
 if(action==='assign')return dialog('确认处理人','仅记录已同意接手的家人。此操作不会发送通知。',owner,save,{type:'assign'});
 if(action==='finish')return dialog('记录最终处置结果','只在核实后结束事件。此记录不会标记为平安。',choose('result','实际结果',['已由家人接手照护，现场处置完成','已由专业人员接手，现场处置完成','已核实发生损失，后续由家人跟进'].slice(0,activeScenario==='scam_transfer_warning'?3:2))+'<label class="check-row"><input type="checkbox" required> 已核实当事人去向及本次风险处置结果</label>',save,{type:'finish'});
 const risk=choose('risk','当前情况',urgentCase()?['紧急情况']:['需要家人帮助','紧急情况'],ticket.risk||(urgentCase()?'紧急情况':''));
 const step=choose('step','最新进展',['等待家人接手','家人正在前往','已联系紧急服务，等待反馈','已到场，正在处理','仍无法联系，继续跟进']);
 dialog('跟进本次事件','请用电话联系家人或紧急服务，再记录已经采取的措施。此处无法呼叫救援。',owner+risk+step+'<label class="field-label">补充说明（选填）<input name="note" maxlength="60" placeholder="请勿填写敏感信息"></label>',save+(ticket.risk?button('finish','已完成处置，记录结果')+button('safe','已确认平安，去核实') :''),{type:'manage',source});
}
function saveCase(type,data,source){
 if(!state.active_alert)return;
 if(type==='finish'){ticket.outcome=data.get('result');closeAlert(ticket.owner,ticket.outcome);return}
 ticket.owner=data.get('owner');
 if(type==='manage'){
  ticket.risk=data.get('risk');ticket.step=data.get('step')+(data.get('note')?' · '+data.get('note'):'');
  addEvent(source+'记录：'+ticket.risk+'，'+ticket.owner+'负责。'+ticket.step);
 }else addEvent(ticket.owner+'已接手本次提醒。');
 render();notice('已更新负责人和进展，提醒仍保留。');
}
function rows(){
 const a=state.active_alert,hasCase=a||resolution;
 const today={date:'12.08',time:clock,title:isDemo&&!hasCase?(fixture==='baseline'?scenarioList.find(s=>s[0]===activeScenario)?.[2]:fixtureLabels[fixture]):!isDemo&&hasCase?'晨间问候未获回应':a?.title||ticket.title||(hasCase?'晨间活动异常':'日常守护记录'),owner:ticket.owner||ticket.source||(a?'未接手':hasCase?'家人':'系统'),result:a?liveContext().status:resolution||liveContext().status,open:!!a,events:timeline().map(t=>[t.time,humanText(t)])};
 return [today,...historyRows];
}
function renderHistory(){trend();
 const all=rows(),list=all.filter(x=>filter==='全部'||(filter==='待处理'?x.open:!x.open));
 $('#log-list').innerHTML=list.map(x=>`<details class="event" ${x.open?'open':''}><summary><time>${x.date} <small>${x.time}</small></time><span><strong>${esc(x.title)}</strong><small>${esc(x.owner)} · ${esc(x.result)}</small></span><b class="${x.open?'pending':''}">${x.open?'待处理':'已记录'}</b></summary><div class="event-body">${x.events.map(([t,s])=>`<p><time>${t}</time>${esc(s)}</p>`).join('')}${x.open?'<button class="primary" data-page="child">继续处理提醒 →</button>':''}</div></details>`).join('')||'<p class="empty">没有待处理的事件。</p>';
 document.querySelectorAll('[data-filter]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.filter===filter));
 const today=all[0],open=Number(today.open),total=all.length-1+Number(!!(resolution||state.active_alert));
 $('#week').innerHTML=`<span class="eyebrow">12 月 2 日 — 8 日 · 近七天</span><h2>${open?'还有一件事需要你跟进':'本周暂无待处理提醒'}</h2><p class="muted">12 月 8 日 · ${esc(today.result)}</p><div class="stats">${[['blue','提醒与设备事件',total],['green','已完成',total-open],['purple','待处理',open]].map(([color,label,n])=>`<article class="stat-${color}"><span>${label}</span><strong>${n} 项</strong></article>`).join('')}</div><button data-page="${open?'child':'history'}" class="primary">${open?'继续处理提醒':'查看守护记录'} →</button>`;
 $('#week-events').innerHTML='<h3>本周发生了什么</h3>'+all.map((x,i)=>`<button data-event-index="${i}"><time>${x.date}</time><span><strong>${esc(x.title)}</strong><small>${esc(x.result)}</small></span><b aria-hidden="true">›</b></button>`).join('');
 const clue=consent['AI 问安']&&memories.find(m=>m.mem_id==='m3');
 $('.report-quote').hidden=!clue;if(clue)$('.report-quote p').textContent='来自 12 月 '+Number(clue.updated_at.slice(-2))+' 日的问候';
 $('.warm p').textContent=clue?'问问她膝盖好些了吗，也聊聊今天吃了什么。':'聊聊她最近的生活和安排。';
}
function stopReplay(){clearInterval(replayTimer);replayTimer=null}
function paintFrame(){
 const seq=state.agent_traces;
 frame=Math.min(frame,seq.length-1);
 const item=seq[frame];
 $('#player').innerHTML=item?`<div class="section-title"><strong>openJiuwen · 模拟决策回放</strong><time>${frame+1} / ${seq.length}</time></div><progress max="${seq.length}" value="${frame+1}"></progress>${drawFlow()}<div class="decision"><strong>${esc(item.ts)}　${esc(item.stage)}</strong><p>${esc(item.detail)}</p></div><div class="inline-actions">${button('play',replayTimer?'暂停':frame===seq.length-1?'重新播放':'播放','primary')}${frame===seq.length-1?button('first','回到开头'):button('next','下一步')}${button('last','跳到最后')}</div>`:'';
}
function replay(action){
 const last=state.agent_traces.length-1,playing=replayTimer;
 stopReplay();
 if(action==='play'&&!playing){if(frame>=last)frame=0;say(state.agent_traces[frame].detail);replayTimer=setInterval(()=>{frame=Math.min(last,frame+1);if(frame>=last)stopReplay();paintFrame();say(state.agent_traces[frame].detail)},2200)}
 if(action==='next')frame=Math.min(last,frame+1);
 if(action==='first')frame=0;if(action==='last')frame=last;
 paintFrame();
}
document.addEventListener('click',e=>{
 const link=e.target.closest('[data-event-index]');
 if(link){
  show('history');
  const target=$('#log-list').children[Number(link.dataset.eventIndex)];
  for(const row of $('#log-list').children)row.open=row===target;
  target.querySelector('summary').focus({preventScroll:true});
  target.scrollIntoView({block:'center',behavior:'instant'});
 }
 const f=e.target.closest('[data-filter]');if(f){filter=f.dataset.filter;renderHistory()}
});
