// 只处理老人端收到的新播报。每次切页、切换告警或人工接管都作废旧识别任务。
export function voiceAssistant({active,submit}){
 let enabled=false,task=0,rec,timer,bound,phase='',playing=false,requesting=false,latest,queued;
 const seen=new Set();
 function note(s){
  phase=s;
  const el=document.getElementById('audio-state');
  if(el&&!document.querySelector('#read-greeting[data-reading="1"]')&&el.textContent!==s)el.textContent=s;
 }
 function stop(){
  task++;clearTimeout(timer);bound=null;queued=null;requesting=false;
  if(rec){rec.onend=rec.onerror=rec.onresult=rec.onstart=null;rec.abort();rec=null;Xiaoan.mic(false)}
  if(playing){playing=false;Xiaoan.stop()}
  note('');
 }
 async function toggle(){
  const off=enabled||requesting;
  stop();enabled=false;
  if(off){update(latest);return}
  if(!window.speechSynthesis||!(window.SpeechRecognition||window.webkitSpeechRecognition)){
   note('这个浏览器无法语音对话，请点按钮回答。');return;
  }
  const n=task;
  // 只在明确点击后申请权限。语音识别自行管理采集，探测用的音轨当即关闭。
  if(navigator.mediaDevices?.getUserMedia){
   requesting=true;note('请允许使用麦克风。');update(latest);
   try{
    const stream=await navigator.mediaDevices.getUserMedia({audio:true});
    stream.getTracks().forEach(track=>track.stop());
   }catch(e){
    if(n!==task)return;
    requesting=false;note(e.name==='NotAllowedError'?'麦克风未获允许，您可以点按钮回答。':'麦克风不可用，请点按钮回答。');
    update(latest);return;
   }
   if(n!==task)return;
   requesting=false;
  }
  enabled=true;
  note('语音已开启，听完问候再回答。');
  if(latest?.awaiting_reply&&latest.utterance_id){
   seen.delete(latest.utterance_id);
   receive(latest.voice_tts_text,latest);
  }
  update(latest);
 }
 function receive(text,v){
  if(!enabled||!text||!v?.utterance_id||seen.has(v.utterance_id))return;
  // 发起问安时，语音事件可能先于看板快照到达。等本次告警已同步再播放。
  if(v.awaiting_reply&&!active(v.alert_id)){queued={text,v};return}
  seen.add(v.utterance_id);if(seen.size>128)seen.delete(seen.values().next().value);
  stop();const n=task,id=bound=v.alert_id;
  const u=new SpeechSynthesisUtterance(text);u.lang='zh-CN';u.rate=.92;
  playing=true;note('小安正在说话…');
  u.onerror=()=>{if(n===task){playing=false;note('无法朗读，请点按钮回答。')}};
  u.onend=()=>{
   if(n!==task)return;
   playing=false;note('');
   if(!id||!v.awaiting_reply||!active(id))return;
   try{
    const R=window.SpeechRecognition||window.webkitSpeechRecognition;
    const r=rec=new R();r.lang='zh-CN';r.interimResults=false;r.continuous=false;
    const fallback=()=>{if(task===n){stop();note('未听清，请点击按钮或输入文字。')}};
    r.onstart=()=>{if(task===n){Xiaoan.mic(true);note('正在听，请说出您的情况…')}};
    r.onerror=e=>{
     if(task!==n)return;
     if(['not-allowed','service-not-allowed','audio-capture'].includes(e.error)){
      stop();enabled=false;note('麦克风不可用，请点按钮回答。');update(latest);
     }else fallback();
    };
    r.onend=fallback;
    r.onresult=e=>{
     if(task!==n)return;
     const result=e.results?.[e.resultIndex??0];
     if(!result?.isFinal)return;
     const words=result[0]?.transcript?.trim()||'';
     if(!words||words.length>160||!active(id))return fallback();
     stop();note('听到“'+words+'”');submit(id,words);
    };
    timer=setTimeout(fallback,15000);r.start();
   }catch{stop();note('听写不可用，请点击按钮或输入文字。')}
  };
  Xiaoan.play(u);
 }
 function update(v){
  latest=v;
  if(queued&&v?.alert_id===queued.v.alert_id&&v.utterance_id===queued.v.utterance_id&&v.awaiting_reply&&active(v.alert_id)){
   const next=queued;queued=null;receive(next.text,v);
  }else if(queued&&v?.alert_id===queued.v.alert_id&&!v.awaiting_reply)queued=null;
  if(bound&&(bound!==v?.alert_id||rec&&!v.awaiting_reply))stop();
  if(phase.startsWith('听到')&&!v?.awaiting_reply)phase='';
  const b=document.getElementById('auto-talk');
  if(b){b.textContent=requesting?'取消授权请求':enabled?'关闭语音对话':'开启语音对话';b.setAttribute('aria-pressed',String(enabled));note(phase)}
 }
 return {receive,toggle,stop,disable(){stop();enabled=false;latest=null},update};
}
