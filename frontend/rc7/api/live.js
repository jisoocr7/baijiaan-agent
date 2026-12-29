import {isEmergency} from './presentation.js';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
export const actions={
 take_over:'我来跟进',callback_no_answer:'回拨未接通',request_neighbor_visit:'联系邻居',
 neighbor_accepted:'邻居已接单',neighbor_arrived:'已到场',neighbor_unavailable:'无法协助',
 request_backup:'改请备用联系人',report_emergency:'发现危险',safe:'确认平安',handled:'已核实处理完成',professional:'专业人员接手'
};
const visits={requested:'已请求邻居协助',accepted:'邻居已接单',arrived:'已到场，仍需核实',unavailable:'邻居无法协助',backup_requested:'已请求备用联系人'};
const stages={WAITING_ELDER_REPLY:'等待本人回应',WAITING_PHONE_CONFIRM:'等待电话确认',WAITING_CHILD_CONFIRM:'等待家人核实',NEIGHBOR_VISIT_REQUESTED:'请核实协助进度',ESCALATED_TO_COMMUNITY:'已升级至社区',EMERGENCY_TRIGGERED:'紧急求助'};
export function progress(a){
 return [a.owner==='family'?'家人已接手':'',stages[a.status],visits[a.visit],a.handling==='callback_no_answer'?'回拨未接通':''].filter(Boolean).join(' · ');
}
export function clock(a){
 return a&&!a.resolved&&Number.isFinite(a.deadline)?'<div class="live-clock">'+esc(stages[a.status]||'等待核实')+' <time data-deadline="'+a.deadline+'"></time></div>':'';
}
export function tick(){
 for(const t of document.querySelectorAll('[data-deadline]')){
  const n=Math.ceil(+t.dataset.deadline-Date.now()/1000);
  t.textContent=n>0?'剩余 '+Math.floor(n/60)+':'+String(n%60).padStart(2,'0'):'等待服务器更新';
 }
}
export function controls(a){
 const owned=a.owner==='family',visit=a.visit||'none',missed=a.handling==='callback_no_answer';
 const emergency=isEmergency(a);
 const outcomes=emergency||a.category==='scam_risk'?['professional','handled']:['safe','handled','professional'];
 const prompts={
  requested:'请联系邻居，确认能否上门。',
  accepted:'邻居已接单，到场后请记录进度。',
  arrived:'邻居已到场，请核实本人情况和处置结果。',
  unavailable:'邻居无法协助，请改联系备用联系人。',
  backup_requested:'请联系备用联系人，核实现场情况后记录结果。',
  backup:'请向备用联系人确认能否上门。'
 };
 const choices=[];
 if(visit==='none'&&!missed){
  if(!owned)choices.push('take_over');
  choices.push('callback');
 }
 choices.push(...({none:['request_neighbor_visit'],requested:['neighbor_accepted','neighbor_unavailable'],backup:['neighbor_accepted','neighbor_unavailable'],accepted:['neighbor_arrived','neighbor_unavailable'],unavailable:['request_backup']}[visit]||[]));
 if(!emergency)choices.push('report_emergency');
 const hint=prompts[visit]||(missed?'回拨未接通，请联系邻居协助核实。':owned?'请用手机回拨本人，再记录通话结果。':'');
 const done=visit==='arrived'||visit==='backup_requested';
 const next=hint?'<div class="follow-next" tabindex="-1" role="status"><strong>'+(owned?'家人已接手':'跟进中')+'</strong><span>'+hint+'</span></div>':'';
 function buttons(list,op){return list.map((key,i)=>{
  const primary=i===0&&(op==='resolve'||!done);
  const attrs=key==='callback'?'data-op="callback"':'data-op="'+op+'" data-key="'+key+'"';
  return '<button class="'+(primary?'primary':'')+'" '+attrs+'>'+(key==='callback'?'记录回拨结果':actions[key])+'</button>';
 }).join('')}
 const visible=done?[]:choices.slice(0,1);
 const rest=choices.filter(k=>!visible.includes(k)&&k!=='report_emergency');
 return clock(a)+next+(visible.length?'<div class="rc-actions">'+buttons(visible,'action')+'</div>':'')+
 (!emergency?'<button class="danger-text urgent-action" data-op="action" data-key="report_emergency">发现危险</button>':'')+
 (rest.length?'<details class="follow-more" data-section="follow-'+esc(a.alert_id)+'"><summary>其他处理方式</summary><div class="rc-actions">'+buttons(rest,'action')+'</div></details>':'')+
 '<details class="live-end" '+(done?'open':'')+'><summary>核实结果并结案</summary><div class="rc-actions">'+buttons(outcomes,'resolve')+'</div></details>';
}
export function history(h,brief=false){
 const list=Array.isArray(h?.records)?h.records:[];
 return '<article class="panel"><h3>近七天处置记录</h3><p class="case-status">待跟进 '+esc(h.pending)+'　已完成 '+esc(h.completed)+'　被新事件取代 '+esc(h.superseded)+'</p>'+
 (brief?'<button data-page="history">查看处置记录 →</button>':list.map(r=>'<div class="case-row"><strong>'+esc(({morning_anomaly:'晨间问安',sos:'主动求助',emergency:'紧急报警',device_fault:'设备维护',scam_risk:'防骗提醒'})[r.category]||'家人提醒')+'</strong> · '+esc(r.outcome==='superseded'||r.status==='SUPERSEDED'?'已被新事件取代':actions[r.outcome]||(r.resolved?'已结束':progress(r)||'待跟进'))+'<small>'+esc(r.updated)+'</small></div>').join('')||'<p>暂无处置记录</p>')+'</article>';
}
export function evidence(id,trace){
 if(!id)return '';
 const steps=trace?.id===id?trace.steps:null;
 return '<div class="evidence"><button data-op="inspect">查验本次 MCP 调用</button>'+
 (steps?steps.map(t=>'<div class="case-row" data-source="'+esc(t.source)+'"><strong>'+esc(t.stage)+'</strong><small>'+esc([({internal_tool:'内部工具',mcp:'MCP 通信',workflow:'工作流',agent:'智能体'})[t.source]||t.source,t.ts,Number.isFinite(t.latency_ms)?t.latency_ms+' ms':'',...(Array.isArray(t.tool_calls)?t.tool_calls:[])].filter(Boolean).join(' · '))+'</small></div>').join('')||'<p>本次暂无步骤</p>':'<p>尚未取得本次执行记录</p>')+'</div>';
}
export function toolbar(ready,a,name){
 const links='<div class="role-links"><a target="_blank" rel="noopener" href="demo.html#elder">老人端 ↗</a><a target="_blank" rel="noopener" href="index.html#child">子女端 ↗</a></div>';
 if(a)return '<div class="live-links"><strong>'+esc(name)+'的家</strong>'+links+(a.resolved?'<button data-op="start" data-key="fast" '+(ready?'':'disabled')+'>再次问安</button><button data-op="start" data-key="normal" '+(ready?'':'disabled')+'>正常计时</button>':'')+'</div>';
 return '<section class="welcome"><div><h2>让小安问声早</h2><p>先打开老人端，听完问候可以说话或点按钮回答。</p>'+links+
 '<div class="rc-actions"><button class="primary" data-op="start" data-key="fast" '+(ready?'':'disabled')+'>'+(ready?'发起问安 · 加速':'等待实时连接')+'</button><button data-op="start" data-key="normal" '+(ready?'':'disabled')+'>正常计时</button></div></div>'+Xiaoan.slot('elder')+'</section>';
}
