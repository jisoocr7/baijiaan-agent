// 复赛离线体验。语音和设备信号只更新演示会话。
const previewParams=new URLSearchParams(location.search);
const normalFamily=!isDemo&&previewParams.get('day')==='normal';
const localScenario=previewParams.get('scene');
let recorder=null,listenTimeout;
function stopListening(){
 const r=recorder;if(r)Xiaoan.mic(false);recorder=null;clearTimeout(listenTimeout);
 if(r){r.onend=r.onresult=r.onerror=null;r.abort()}
}
function listen(){
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
 const note=$('#listen-note');
 if(!Recognition){note.textContent='此浏览器不支持听写，可直接输入或选择快捷回复。';return}
 if(recorder){stopListening();note.textContent='听写已停止。';$('#listen').textContent='开始听写';return}
 if(window.speechSynthesis)Xiaoan.stop();
 const done=message=>{
  if(!recorder)return;
  stopListening();note.textContent=message;$('#listen').textContent='开始听写';
 };
 try{
  const r=recorder=new Recognition();r.lang='zh-CN';r.maxAlternatives=1;
  r.onresult=e=>{$('#spoken').value=e.results[0][0].transcript.slice(0,80);done('请核对文字，再选择处理方式。')};
  r.onerror=()=>done('未能取得语音，请检查麦克风权限或直接输入。');
  r.onend=()=>done('听写已结束。');
  note.textContent='正在听写，请说话…';$('#listen').textContent='停止听写';
  listenTimeout=setTimeout(()=>done('听写超时，仍可使用文字输入。'),15000);r.onstart=()=>{if(recorder===r)Xiaoan.mic(true)};r.start();
 }catch{stopListening();note.textContent='无法启动听写，请直接输入。';$('#listen').textContent='开始听写'}
}
function renderStudio(){
 if(!isDemo)return;
 stopListening();
 const morning=activeScenario==='morning_anomaly_no_reply'&&fixture==='baseline'&&!!state.active_alert;
 const studio=$('#studio');
 studio.hidden=!morning;
 studio.innerHTML=morning?`<div class="section-title"><h3>老人端 · 语音问候</h3><span class="tag">仅本次演示</span></div>
 <div class="elder-offline">${Xiaoan.slot('elder')}<strong>王奶奶，早上好，今天感觉怎么样？</strong><div class="rc-actions"><button id="read-hello">听问候</button><button id="quick-ok">我很好，刚起床</button><button id="quick-sos">我需要帮助</button></div></div><p class="muted">说一句话或输入文字。听写由浏览器处理，可能使用在线服务，请勿说出真实个人信息。</p>
 <div class="listen-row"><input id="spoken" aria-label="老人回应" placeholder="例如，我刚起床，需要家人帮忙" maxlength="80"><button id="listen">开始听写</button></div>
 <p class="muted" role="status" id="listen-note">听写不会自动解除提醒。</p>
 <div class="inline-actions"><button id="reply-log" class="primary">记录回应，继续核实</button><button id="help-now">需要帮助</button><button id="water">模拟水壶通电</button></div>
 <p class="muted">录入回应后，核实平安可点击上方回拨按钮。设备变化单独记录，不代替本人确认。</p>`:'';
 if(!morning)return;
 $('#help-now').disabled=!!ticket.risk;
 $('#reply-log').disabled=!!ticket.risk;
 $('#read-hello').onclick=()=>{
 if(!window.speechSynthesis)return notice('当前浏览器无法朗读。');
 Xiaoan.stop();const u=new SpeechSynthesisUtterance('王奶奶，早上好，今天感觉怎么样？');u.lang='zh-CN';u.rate=.88;Xiaoan.play(u);
 };
 $('#quick-ok').disabled=!!ticket.risk||!!ticket.responded;
 $('#quick-ok').onclick=()=>$('#reply').click();
 $('#quick-sos').onclick=()=>$('#help-now').click();
 $('#quick-sos').disabled=!!ticket.risk;
 $('#listen').onclick=listen;
 $('#listen').disabled=!!ticket.risk;
 $('#reply-log').onclick=()=>{
  const value=$('#spoken').value.trim();
  if(!value){$('#listen-note').textContent='请先输入或听写一句回应。';$('#spoken').focus();return}
  advance();addEvent('老人回应：“'+value+'”，待家人核实。');ticket.responded=true;
  render();notice('已记录回应，请继续核实。');
 };
 $('#help-now').onclick=()=>{
  stopListening();if(ticket.risk==='紧急情况'){caseDialog('manage');return}ticket.risk='需要家人帮助';ticket.step='老人请求帮助，等待家人跟进。';
  advance();addEvent(ticket.step);render();notice('已保留提醒，请更新处理进展。');
 };
 $('#water').disabled=!!ticket.water;
 $('#water').onclick=()=>{
  advance();ticket.water=true;const plug=state.devices.find(d=>d.type==='smart_plug');
  plug.last_value='1520 W（正在用电）';plug.last_seen=sampleDate+'T'+clock+':00+08:00';
  addEvent('水壶插座功率升至 1520 W，出现新活动信号。');render();notice('已更新设备读数，等待核实。');
 };
}
function trend(){
 const today=fixture==='normal'||activeScenario==='daily_greeting_report'||activeScenario==='prompt_injection_defense'||activeScenario==='mmwave_self_check_fault';
 const water=ticket.water&&timeline().find(t=>t.text.includes('1520 W'))?.time;
 const values=[48,51,47,53,null,49,today?52:water?Number(water.slice(0,2))*60+Number(water.slice(3))-360:null];
 const label=n=>n===null?'无记录':('0'+(6+Math.floor(n/60))).slice(-2)+':'+String(n%60).padStart(2,'0');
 const upper=Math.max(78,...values);
 const points=values.map((v,i)=>[35+i*90,v===null?null:105-75*(v-40)/(upper-40)]);
 const line=points.map(([x,y],i)=>y===null?'':`<circle cx="${x}" cy="${y}" r="6" fill="#4674d7" stroke="white" stroke-width="3"/>`).join('');
 const curve=points.slice(1).map(([x,y],i)=>y===null||points[i][1]===null?'':`<path d="M${points[i].join(' ')} L${x} ${y}" stroke="#7299e9" stroke-width="4"/>`).join('');
 const reference=105-750/(upper-40);
 $('#trend').innerHTML=`<h3>晨间水壶用电</h3><p class="muted">12 月 2 日至 8 日 · ${values.filter(v=>v!==null).length} 天有记录。缺少读数不代表没有起床。</p>
 <div class="chart-scroll"><svg viewBox="0 0 610 158" role="img" aria-label="${values.map((v,i)=>(i+2)+'日 '+label(v)).join('，')}">
 <path d="M15 ${reference}H595" stroke="#99adbf" stroke-dasharray="5 6" stroke-width="2"/>${curve}${line}
 ${points.map(([x,y],i)=>`<text x="${x}" y="${y===null?93:y-15}" fill="${y===null?'#85520f':'#314e84'}">${label(values[i])}</text><text x="${x}" y="141" fill="#566984">12/${i+2}</text>`).join('')}</svg></div><small>虚线为 06:50，断点表示当天没有可用读数。</small>`;
}
function drawFlow(){
 const list=state.agent_traces;
 return '<div class="flow" aria-label="决策步骤">'+list.map((t,i)=>`<button data-frame="${i}" aria-label="${esc(t.stage)}" aria-current="${i===frame?'step':'false'}" class="${i<frame?'past':''}">${i+1}</button>`).join('')+'</div>';
}
document.addEventListener('click',e=>{
 const step=e.target.closest('[data-frame]');
 if(step){stopReplay();frame=Number(step.dataset.frame);paintFrame();say(state.agent_traces[frame].detail)}
});
window.addEventListener('pagehide',()=>{stopListening();stopReplay();Xiaoan.stop()});
document.addEventListener('visibilitychange',()=>{if(document.hidden){stopListening();stopReplay();if(isDemo)paintFrame();Xiaoan.stop()}});
