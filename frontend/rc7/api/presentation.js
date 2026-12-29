const esc=v=>String(v??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
export function source(d){
 return ({hardware:'真实硬件',sample:'样例设备',simulated:'模拟设备'})[d.source_kind]||(d.is_real_hardware===true?'真实设备':d.is_real_hardware===false?'模拟设备':'来源未知');
}
export function sample(d){
 return typeof d.sample_ts==='number'?d.sample_ts*(d.sample_ts<1e12?1000:1):Date.parse(d.sample_ts||d.last_seen);
}
export function facts(d){
 const event=d.last_event;
 return '<small>'+esc(({fresh:'已更新',stale:'数据过期',unknown:'更新时间未知',offline:'设备离线',live:'实时上报',fault:'设备异常'})[d.liveness]||d.liveness||'更新时间未知')+' · 最近事件 '+esc(typeof event==='object'?event?.type||'暂无':event||'暂无')+'</small>';
}
export function plug(d,value,status,stamp,note=''){
 const watts=Number.isFinite(d.power_w)?d.power_w:null;
 const reading=watts===null?'暂无读数':esc(watts)+' W';
 const valid=status==='记录可用';
 return `<div class="device plug"><div class="section-title"><strong>${esc(d.name||'智能插座')}</strong><span class="tag">${d.online===true?'在线':d.online===false?'离线':'连接未知'}</span></div>
 ${note}<p><b>${reading}</b>${watts===null?'':valid?' · 最新上报功率':' · 历史读数'}</p><small>${source(d)} · ${status}</small><small>${d.sample_ts?'采样时间':'最近上报'} ${stamp||'未知'}</small>${facts(d)}</div>`;
}
export function greeting(a){
 return a?.category==='morning_anomaly'&&a.voice_prompt||'王奶奶，早上好。今儿感觉咋样？';
}
export function isEmergency(a){
 return ['emergency','sos'].includes(a?.category)||['EMERGENCY_TRIGGERED','ESCALATED_AFTER_DISTRESS_REPLY'].includes(a?.status);
}
export function elderView(a,answer,v,countdown){
 const same=v?.alert_id===a?.alert_id?v:null;
 const emergency=a&&!a.resolved&&(isEmergency(a)||same?.interaction_state==='emergency');
 const waiting=!emergency&&a?.category==='morning_anomaly'&&!a.resolved&&same?.awaiting_reply!==false;
 const words=same?.voice_tts_text||(emergency?(a.voice_prompt||a.title):waiting?greeting(a):a?.resolved?(answer||'这次提醒已经结束。'):a?.voice_prompt||'您好，我是小安。');
 const help=emergency?(a.owner==='family'?'家人正在跟进':'等待家人核实'):'';
 const extra=waiting?'<button class="text-action" data-op="reply">打字回答</button>':(!a||a.resolved)?'<button class="text-action" data-op="start" data-key="fast">试试晨间问安</button>':'';
 return `<article class="elder-screen ${emergency?'alarm':''}">${Xiaoan.slot('elder')}
 <p id="greet-text" aria-live="polite">${esc(words).replace(/^[^。！!？?]{1,12}[。！!？?](?=.)/u,'<span class="phrase">$&</span>')}</p>
 ${emergency?'<h2>'+help+'</h2>':''}
 <div class="elder-voice"><button id="auto-talk" aria-describedby="voice-notice">开启语音对话</button><button id="read-greeting">再听一遍</button></div>
 <div role="status" id="audio-state" aria-live="polite"></div>
 <div class="elder-buttons" data-alert="${esc(a?.alert_id)}">
 ${waiting?'<button class="ok" data-op="safe">我没事</button>':''}
 ${emergency?'<button class="primary" data-page="child">看家人回复</button>':'<button class="sos" data-op="sos">我需要帮助</button>'}</div>
 ${extra}${countdown}
 <small id="voice-notice">开启后，小安会在问安时听您说话，<br>把回答转成文字并提交。仅供演示。</small></article>`;
}
export const tools={route_iot_event:'紧急直达',check_sensor_health:'离线自检',get_iot_routing_metrics:'路由统计'};
export function technical(d,mcp){
 const recent=d.agent_traces||[],urgent=recent.find(t=>t.route==='urgent_bypass_llm'&&t.alert_id&&t.alert_id===d.active_alert?.alert_id);
 const bypass=urgent&&['sos','emergency'].includes(d.active_alert?.category);
 const agents=recent.filter(t=>t.model||t.route==='openjiuwen_agent');
 return `<div class="tech-panel"><span class="eyebrow">openJiuwen</span>
 <h3>${bypass?'紧急直达 · 0 Token':agents.length?'智能体协作 · '+agents.length+' 条模型相关轨迹':'规则预筛 · 按风险选择处理路径'}</h3>
 <p>${bypass?'本次紧急路由跳过大模型。'+(Number.isFinite(urgent.latency_ms)?'该步骤耗时 '+urgent.latency_ms+' ms。':''): '普通事件优先由规则处理，复杂情境交给智能体。紧急路由跳过模型，不消耗推理 Token。'}</p>
 <div class="section-title"><strong>MCP 工具实测</strong><small>独立样本 · 不产生家庭告警</small></div>
 <div class="rc-actions">${Object.entries(tools).map(([key,name])=>`<button data-tool="${key}">${name}</button>`).join('')}</div>
 <div class="mcp-note" role="status">${esc(mcp||'')}</div></div>`;
}
export function toolResult(name,d){
 if(name==='route_iot_event')return d.route==='urgent_bypass_llm'?'CO 报警样本 → 跳过模型 · 0 Token':String(d.route||'未返回处理路径');
 if(name==='check_sensor_health')return d.healthy===false?'离线样本 → 自检未通过':d.healthy===true?'自检通过':'未返回结论';
 return '累计 '+(d.total_events??'—')+' 次 · 模型调用节省 '+(d.llm_saved_pct??'—')+'%';
}
