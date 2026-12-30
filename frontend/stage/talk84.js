// Local dialogue. Only explicit replies can enter the existing confirmation flow.
const Talk84=(()=>{
 const box=document.createElement('dialog');
 box.id='talk84';box.setAttribute('aria-labelledby','words84');
 box.innerHTML=`<h2 id="words84" aria-live="polite"></h2><p id="heard84"></p>
 <button id="listen84" class="main8">说话</button>
 <form><input maxlength="120" aria-label="和小安说话" placeholder="也可以打字"><button>发送</button></form>
 <button id="leave84">返回</button>`;
 document.body.append(box);
 const find=q=>box.querySelector(q),words=find('h2'),heard=find('p'),listen=find('#listen84'),input=find('input');
 let recognition,timer,answer;
 function stop(){
  const current=recognition;recognition=null;clearTimeout(timer);
  if(current){try{current.abort()}catch{}Xiaoan.mic(false)}
  Xiaoan.stop();listen.textContent='继续说话';
 }
 function close(){if(box.open){stop();box.close()}}
 find('#leave84').onclick=close;
 box.oncancel=close;
 window.addEventListener('pagehide',close);
 document.addEventListener('visibilitychange',()=>{if(document.hidden)close()});
 function say(t){
  words.textContent=t;
  if(window.speechSynthesis&&window.SpeechSynthesisUtterance){
   const u=new SpeechSynthesisUtterance(t);u.lang='zh-CN';Xiaoan.play(u);
  }
 }
 function start(){
  stop();
  const Voice=window.SpeechRecognition||window.webkitSpeechRecognition;
  listen.hidden=!Voice;
  const fallback=()=>{stop();words.textContent='语音暂时用不了，请打字告诉我。';input.focus()};
  if(!Voice)return fallback();
  try{
   const rec=recognition=new Voice();rec.lang='zh-CN';rec.interimResults=false;
   words.textContent='我在听，您说。';heard.textContent='';listen.textContent='停止聆听';Xiaoan.mic(true);
   rec.onresult=e=>{if(recognition===rec)answer(e.results[0][0].transcript)};
   rec.onend=()=>{if(recognition===rec){stop();words.textContent='没听清，请再说一次。'}};
   rec.onerror=e=>{if(recognition===rec)e.error==='no-speech'?rec.onend():fallback()};
   timer=setTimeout(rec.onend,60000);rec.start();
  }catch{fallback()}
 }
 listen.onclick=()=>{if(!recognition)return start();stop();words.textContent='想说话时，再点一下。'};
 find('form').onsubmit=e=>{e.preventDefault();answer(input.value)};
 function open(s,title,ask){
  input.value='';heard.textContent='';
  answer=raw=>{
   stop();
   const text=raw.trim(),t=text.replace(/[，。！？,.!?\s]/g,'');
   if(!t){words.textContent='您想说什么？';return}
   input.value='';heard.textContent='您说「'+text+'」';
   const urgent=s.urgent&&s.phase!=='done';
   if(urgent)return say(title);
   if(/救命|我需要帮助|帮帮我|我不舒服|我不好|我摔倒了/.test(t)){close();return ask('help')}
   if(/^(我很好|我没事|我很安全|我平安|我挺好的|我很好别担心|睡得很好)$/.test(t)&&!s.answer&&['ask','notified','follow'].includes(s.phase)&&s.scene!=='scam'){close();return ask('reply')}
   if(s.phase==='daily'&&/^(早上好|早安|你好|小安你好|我很好|我挺好的)$/.test(t)){close();return ask('greeted')}
   if(/几点|时间/.test(t))return say('现在是'+new Date().toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'}));
   if(/几号|星期几|几月/.test(t))return say('今天是'+new Date().toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'long'}));
   if(/再说|再听|提醒|设备|刚才/.test(t))return say(title);
   if(/女儿|电话/.test(t))return say('点返回，再点「给女儿打电话」。');
   if(/^(小安|小安你好|你好|早安|早上好|在吗)$/.test(t))return say('王奶奶，我在呢！');
   say('我还没听懂。您可以问我几点了，或让我再说一遍。');
  };
  box.showModal();start();
 }
 return {open,close,isOpen:()=>box.open};
})();
