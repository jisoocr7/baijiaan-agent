// Local, session-only voice controls. Never persist microphone samples.
const Talk84=(()=>{
 const offline=location.pathname.indexOf('/demo/')!==0;
 const $=q=>document.querySelector(q);
 document.body.insertAdjacentHTML('beforeend',`<dialog id="prefsSheet" aria-label="语音与隐私">
 <div class="prefsHead14"><button id="return11" class="back12">返回</button><h2>语音与隐私</h2></div>
 <h3>小安什么时候听</h3>
 <button data-mode="off">点小安后才听</button>
 <button data-mode="once">主动问候后也听 6 秒</button>
 <button data-mode="wake">也可以喊「小安」</button>
 <p>开启呼唤后，老人端在前台时会持续收音，在本机判断是否喊了小安。切到后台暂停，刷新后关闭。</p>
 <h3>问候声音</h3>
 <div class="accent13"><button data-accent="henan">河南话</button><button data-accent="mandarin">普通话</button></div>
 <button id="sample13">试听问候</button>
 <p>河南话用于部分常用语，其余用普通话。对话录音不保存，发送的亲情留言在浏览器中保存。</p>
 <h3>家人能看到什么</h3>
 <label class="consent14"><input type="checkbox" id="autoRisk14">自动提醒孩子核实风险</label>
 <p>您提到可疑来电或转账时，只分享风险类型。关闭后，每次先问您。</p>
 <label class="consent14"><input type="checkbox" id="weekPref14">平安周报</label>
 <p>只统计最近七天的问安、平安确认和协助次数。关闭后删除统计。</p>
 <span id="saved14" role="status"></span></dialog>
 <dialog id="talk84" aria-label="和小安说话">
 <div class="navVoice13"><button id="leave84" class="back12">返回</button><button id="clear12">清空对话</button><button id="help13">求助</button></div>
 <section class="lines13"><div id="stageLabel13">小安</div><p id="heard84" hidden></p><h2 id="words84" aria-live="polite">我在呢，您想聊点什么？</h2></section>
 <div class="tools13">
 <div id="confirm14" hidden><button id="allow14">提醒孩子</button><button id="deny14">先不用</button></div>
 <span id="state13" role="status"></span>
 <div class="action13">
 <button id="listen84" type="button"><span class="sound13" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span><span id="micText13">开始说话</span></button>
 <button type="button" id="type13"><svg width="24" height="22" viewBox="0 0 24 22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="1" y="3" width="22" height="16" rx="3"/><path d="M5 8h.1M9.5 8h.1M14 8h.1M18.5 8h.1M5 11h.1M9.5 11h.1M14 11h.1M18.5 11h.1M8 15h8"/></svg>打字</button>
 </div>
 <form hidden><button id="toVoice13" type="button">语音</button><input autocomplete="off" aria-label="和小安说话" placeholder="写下想说的话" maxlength="120"><button type="submit">发送</button></form></div></dialog>`);
 const sheet=$('#prefsSheet'),box=$('#talk84'),input=$('#talk84 input');
 if(!offline){
   sheet.querySelector('h3').textContent='网页体验使用文字输入';
   sheet.querySelector('p').textContent='点小安后可以输入“我没事”或“我需要帮助”。语音识别需要在本机启动语音服务。';
   sheet.querySelectorAll('[data-mode]').forEach(b=>b.hidden=true);
   $('#toVoice13').hidden=true;
 }
 let conversation=[],riskPending='';
 const riskKey='bja14.alert', weekKey='bja14.week';
 function enabled(key){try{return localStorage.getItem(key)==='yes'}catch{return false}}
 function reflectConsent(){
   $('#autoRisk14').checked=enabled(riskKey);
   $('#weekPref14').checked=enabled(weekKey);
 }
 for(const [selector,key] of [['#autoRisk14',riskKey],['#weekPref14',weekKey]]){
   $(selector).onchange=e=>{
     try{
       if(e.target.checked)localStorage.setItem(key,'yes');
       else{localStorage.removeItem(key);if(key===weekKey)window.Week14?.clear()}
       $('#saved14').textContent=e.target.checked?'已开启':'已关闭';
     }catch{reflectConsent();$('#saved14').textContent='本机无法保存，请检查浏览器设置。'}
   };
 }
 window.addEventListener('storage',ev=>{if([null,riskKey,weekKey].includes(ev.key))reflectConsent()});
 function clearRisk(){riskPending='';$('#confirm14').hidden=true}
 function shareRisk(kind){
   if(!state||!['daily','done'].includes(state.phase)||!kind)return;
   pause();clearRisk();
   return send(kind==='suspicious'?'voiceCall':'voicePay');
 }
 function declineRisk(){
   pause();clearRisk();speak('好的，这次不提醒孩子。先别转钱。',resumeTalk);
 }
 $('#allow14').onclick=()=>shareRisk(riskPending);
 $('#deny14').onclick=declineRisk;
 let epoch=0,mode='off',state,send,media,context,work,timeout,watchdog,greeting,pending,again=false;
 let accent=localStorage.accent13==='mandarin'||!window.Pack13?.hasHenan?'mandarin':'henan';
 let panelVisible=true, rolling=false, audioURL='', ttsLimit, follow, inCall=false, keyboard=false;
 const modeNames={live:'小安在听，请说话',waiting:'正在打开麦克风…',thinking:'小安在想…',talking:'小安在说',quiet:'收音已停',typed:'',decode:'正在听您刚才说的话…'};
 function phase(key,label=modeNames[key]){
   if(!box.open)return;
   box.dataset.phase=key;
   $('#state13').textContent=label;
   $('#micText13').textContent=({live:'停止收音',waiting:'取消收音',thinking:'重新说',talking:'打断小安',decode:'重新说'})[key]||'继续说话';
   $('#listen84').setAttribute('aria-pressed',String(key==='live'));
   document.body.dataset.speech=key;
 }
 function typing(on){
   keyboard=on;
   $('#talk84 form').hidden=!on;
   $('.action13').hidden=on;
   if(on){rolling=false;phase('typed');input.focus()}
 }
 function show(msg,live=false){
   const hint=$('#voice11');
   if(hint){hint.textContent=msg;hint.dataset.live=live?'yes':'no'}
   if(!box.open||!msg)return;
   if(live)return phase('live');
   if(msg.includes('打开麦克风'))return phase('waiting');
   if(msg.includes('稍等一下'))return phase('decode');
   if(msg.includes('想一想'))return phase('thinking');
   $('#words84').textContent=msg;
   $('.lines13').scrollTop=0;
 }
 function release(){
   clearTimeout(timeout);clearInterval(watchdog);
   if(work){work.port.onmessage=null;work.disconnect()}
   media?.getTracks().forEach(t=>t.stop());
   if(context&&context.state!=='closed')context.close().catch(()=>{});
   work=media=context=null;
 }
 function pause(){
   epoch++;release();pending?.abort();pending=null;
   clearTimeout(ttsLimit);clearTimeout(follow);
   greeting?.pause();greeting=null;
   if(audioURL){URL.revokeObjectURL(audioURL);audioURL=''}
   window.speechSynthesis?.cancel();show('');
 }
 function hideTalk(){
   clearRisk();box.close();delete document.body.dataset.speech;rolling=false;keyboard=false;
 }
 function reset(){conversation=[];pause();state=send=null;hideTalk();sheet.close();again=false}
 const valid=t=>t===epoch&&!!state&&!document.hidden&&!inCall&&panelVisible;
 async function speak(msg,after,preview=false){
   const t=epoch;
   if(!valid(t))return;
   const pack=window.Pack13;
   let track=pack?.match(msg,accent);
   if(!preview){
     const caption=track?pack?.caption?.(msg,accent)||msg:msg;
     if(box.open||!['王奶奶，早上好！今天睡得怎么样？','家人端已有求助提醒','收到了，您没事就好。'].includes(msg))show(caption);
     phase('talking',track?'小安在说':'正在准备声音…');
   }
   let done=false;
   const finish=()=>{
     if(done||!valid(t))return;
     done=true;clearTimeout(ttsLimit);
     if(audioURL){URL.revokeObjectURL(audioURL);audioURL=''}
     greeting=null;
     if(box.open)phase(keyboard?'typed':rolling?'waiting':'quiet');
     follow=setTimeout(()=>{if(valid(t))after?.()},180);
   };
   function system(){
     if(!valid(t)||done)return;
     if(!window.speechSynthesis||!window.SpeechSynthesisUtterance){finish();return}
     const u=new SpeechSynthesisUtterance(msg);
     u.lang='zh-CN';u.rate=.94;
     const voices=window.speechSynthesis.getVoices?.().filter(v=>/^zh/i.test(v.lang)&&v.localService)||[];
     const local=voices.find(v=>/natural|xiaoxiao|yunxi|晓晓|自然/i.test(v.name))||voices[0];
     if(local)u.voice=local;
     u.onend=u.onerror=finish;phase('talking');
     try{speechSynthesis.speak(u)}catch{finish()}
   }
   if(offline&&!track&&msg.length<=140){
     const ctrl=pending=new AbortController(),timer=setTimeout(()=>ctrl.abort(),Math.min(13000,Math.max(5500,msg.length*120)));
     try{
       const res=await fetch('/say',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:msg,signal:ctrl.signal});
       if(res.ok&&valid(t)){const blob=await res.blob();if(valid(t))track=audioURL=URL.createObjectURL(blob)}
     }catch{}finally{clearTimeout(timer);if(ctrl===pending)pending=null}
   }
   if(!valid(t))return;
   ttsLimit=setTimeout(()=>{if(valid(t)){greeting?.pause();window.speechSynthesis?.cancel();finish()}},Math.max(7500,msg.length*490+2200));
   if(!track)return system();
   const player=greeting=new Audio(track);
   phase('talking');
   player.onended=finish;
   let failed=false;
   player.onerror=()=>{if(!failed){failed=true;system()}};
   player.play().catch(()=>player.onerror?.());
 }
 function idle(){
   if(!state||!panelVisible||inCall||document.hidden||box.open||sheet.open||document.querySelector('dialog[open]'))return;
   if(state.phase==='ask'&&state.backend15?.speaker)return;
   if(mode==='wake'&&(!state.urgent||state.phase==='done'))listen('wake');
   else if(state.urgent&&state.phase!=='done')show('本机演示，未拨出电话');
   else show('');
 }
 function resumeTalk(){
   if(!state||!panelVisible||inCall||document.hidden)return;
   if(box.open){if(rolling&&!keyboard)listen('conversation');else phase(keyboard?'typed':'quiet')}
   else idle();
 }
 function closeForCall(){inCall=true;pause();hideTalk();sheet.close()}
 function resume(){
   inCall=false;
   if(state?.phase==='ask'&&mode!=='off'&&!document.hidden&&!document.querySelector('dialog[open]'))greet();
   else idle()
 }
 async function decode(pcm,t){
   const ctrl=pending=new AbortController();
   const limit=setTimeout(()=>ctrl.abort(),12000);
   try{
     const res=await fetch('/hear',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:pcm,signal:ctrl.signal});
     if(!res.ok)throw Error();
     return (await res.json()).text;
   }finally{clearTimeout(limit);if(pending===ctrl)pending=null}
 }
 function problem(t){
   if(t!==epoch)return;
   pause();mode='off';rolling=false;
   if(state?.phase==='ask')document.querySelector('.elder .copy8 p').textContent='请检查麦克风。';
   if(box.open){typing(true);phase('typed','麦克风未连接或未授权，可打字或重试语音')}
   else show('麦克风暂不可用，点小安可打字。');
 }
 async function listen(kind){
   if(!state||!panelVisible||document.hidden||inCall)return;
   pause();
   if(!offline){
     mode='off';rolling=false;
     if(box.open){typing(true);phase('typed','网页体验请打字，语音识别在本机运行')}
     else show('网页体验支持打字，请点小安输入。');
     return;
   }
   const t=epoch,wake=kind==='wake';
   const start=performance.now();
   let voiced=0,quiet=0,max=0,last=start,frames=[],busy=false;
   try{
     show('正在打开麦克风…');
     const ctx=context=new AudioContext({sampleRate:16000});
     await ctx.resume();if(!valid(t))return;
     if(ctx.sampleRate!==16000)throw Error();
     await ctx.audioWorklet.addModule('/pcm.js');if(!valid(t))return;
     const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}});
     if(!valid(t)){stream.getTracks().forEach(tr=>tr.stop());return}
     media=stream;
     const tr=stream.getAudioTracks()[0];
     tr.onended=tr.onmute=()=>{if(media===stream)problem(t)};
     work=new AudioWorkletNode(ctx,'input-frames');
     work.onprocessorerror=()=>problem(t);
     const status=wake?'本机唤醒已开 · 喊「小安」试试':'小安在听，您直接说就好';
     show(status,true);last=performance.now();
     watchdog=setInterval(()=>{if(!busy&&performance.now()-last>1400)problem(t)},500);
     async function finish(){
       if(!valid(t)||busy)return;
       if(!stream.active||tr.muted)return problem(t);
       if(!wake&&kind==='conversation'&&voiced<2){
         pause();rolling=false;phase('quiet','没听见说话，收音已停');return
       }
       if(max===0&&!wake)return problem(t);
       if(wake&&voiced<2){frames=[];voiced=quiet=max=0;return}
       busy=true;
       const pcm=new Int16Array(frames.length*512);
       frames.forEach((f,i)=>{for(let k=0;k<512;k++)pcm[i*512+k]=Math.round(Math.max(-1,Math.min(1,f[k]))*32767)});
       if(!wake){release();show('听到了，稍等一下')}
       try{
         const words=await decode(pcm,t);
         if(!valid(t))return;
         if(wake){
           const match=words.trim().match(/^(?:你好[，, ]*)?小安[，。！、,.!\s]*(.*)$/u);
           if(!match){frames=[];voiced=quiet=max=0;last=performance.now();busy=false;return}
           pause();
           if(state.phase!=='ask'&&!state.urgent)reveal(true);
           if(!match[1])return speak('我在，您说。',()=>box.open?resumeTalk():listen('once'));
           return answer(match[1]);
         }
         answer(words);
       }catch{problem(t)}
     }
     work.port.onmessage=e=>{
       if(busy||!valid(t))return;
       last=performance.now();
       let sum=0;
       for(const x of e.data)sum+=x*x;
       const rms=Math.sqrt(sum/512);
       max=Math.max(max,rms);
       if(rms>.009){voiced++;quiet=0}else quiet++;
       frames.push(e.data);
       if(wake&&voiced===0&&frames.length>12)frames.shift();
       if(frames.length>=(kind==='conversation'?(voiced>=3?435:249):187)||(wake||state.phase!=='ask')&&voiced>=3&&quiet>=30)finish();
     };
     ctx.createMediaStreamSource(stream).connect(work).connect(ctx.destination);
     if(!wake)timeout=setTimeout(finish,kind==='conversation'?14500:6200);
   }catch{problem(t)}
 }
 async function chat(text,t){
   const token=epoch;
   let reply='';
   if(/(?:还记得我|刚才我说|我刚才说|上句我说|刚刚我说|我刚刚说)/.test(t)&&/什么|啥|哪|谁|几|吗/.test(t)){
     const recent=conversation.map(([q])=>q).reverse().filter(q=>!/[?？]|记得我|刚才我说|我刚才说/.test(q));
     const topic=t.match(/我(?:刚才|刚刚)?([^我你说了]{1,3})了?(?:什么|啥)/)?.[1];
     const quote=(topic&&recent.find(q=>q.includes(topic)))||recent[0];
     reply=quote?'您刚才说：“'+quote+'”':'这会儿我还没有听到您说起这件事。您跟我讲讲吧。';
   }
   else if(/(在干[什啥]|在做[什啥]|干嘛呢|忙什么|你在嘛|在忙啥)/.test(t))reply='我在这儿陪您呢。您刚才在忙什么呀？';
   else if(/^(?:小安)?(?:你好|在吗|早|早上好|早安|晚上好|下午好|嗨|在不在)[?？]?$/.test(t))reply='我在呢。今天过得怎么样？';
   else if(/有点闷|好闷|无聊|孤单|寂寞/.test(t))reply='我陪您聊会儿吧。今天有什么事，您想找个人说说吗？';
   else if(/(?:儿子|女儿|闺女).*(?:给我打|打来).*电话/.test(t))reply='跟孩子聊上了呀。你们都说了些什么？';
   else if(/(?:没|没有)摔倒|不需要帮助/.test(t))reply='知道了，我在这儿陪您。';
   else if(/求助.*(?:意思|干什么|做什么|会怎样|会怎么样)|什么是求助/.test(t))reply='点求助，家人那边就会出现提醒。现在是演示，不会拨出电话。';
   else if(/讲.*笑话|说.*笑话/.test(t))reply=conversation.some(([,r])=>r.includes('蜗牛'))?'小鱼问妈妈：“咱家有钱吗？”妈妈说：“当然有，咱家全是水，天天都有流水。”':'蜗牛去朋友家串门，朋友问：“怎么才来？”蜗牛说：“别提了，刚出门就发现忘带东西，回家一趟才想起，家就在背上。”';
   else if(/你是谁|你叫什么|你能做什么|你是干什么/.test(t))reply='我是小安，能陪您聊聊天，也能帮您找到家人。';
   else if(/想(?:我|我的)?(?:孩子|儿子|女儿|闺女|家人)/.test(t))reply='您想他们了呀。想说说他们小时候的事，还是给家里留句话？';
   else if(/天气|下雨|气温/.test(t)&&/会|多少|怎样|怎么样|吗/.test(t))reply='我这里看不到实时天气。您窗外现在是什么样的？';
   else if(/提醒我|定个闹钟|帮我预约/.test(t))reply='我还不能替您设闹钟或预约。要给家人留句话吗？';
   else if(/吃什么药|诊断|处方|药量|用药|能吃.*药/.test(t))reply='这个得请医生或药师帮您判断。要找家人一起问问吗？';
   else{
     if(!offline)return speak('本地对话未启用。您可以报平安，或者说需要帮助。',resumeTalk);
     show('让我想一想…');
     const ctrl=pending=new AbortController(),limit=setTimeout(()=>ctrl.abort(),12000);
     try{
       const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:JSON.stringify({text,history:conversation}),signal:ctrl.signal});
       if(r.ok){
         const raw=(await r.json()).text;
         reply=raw.split(/(?<=[。！？])/).filter(line=>line.trim()&&!/我.{0,6}(闻闻|尝尝|摸摸|浇水|去您家|去你家|马上到|陪.*去)|一起浇水/.test(line)).slice(0,2).join('');
       }
     }catch{}finally{clearTimeout(limit);if(ctrl===pending)pending=null}
   }
   if(!valid(token))return;
   if(!reply)reply='这句话我还没想好怎么接。您愿意再跟我说说吗？';
   conversation=[...conversation,[text,reply]].slice(-3);
   speak(reply,resumeTalk);
 }
 function answer(text){
   if(!state)return;
   pause();
   const s=state,t=text.normalize('NFKC').replace(/[，。！、,.!\s]/g,'');
   if(box.open){$('#heard84').textContent=text&&text!=='quiet'?text:'';$('#heard84').hidden=!$('#heard84').textContent}
   if(riskPending&&t==='不用了')return declineRisk();
   if(/^(?:小安)?(?:返回|退出|不聊了|再见|先这样吧|不用了|先不聊了|结束对话|休息吧)$/.test(t)){close();return}
   const silent=!t||t==='quiet';
   const distress=t.replace(/(?:没有|没|不)(?:摔跤|摔着|摔了|摔一跤|摔了一跤)/g,'').replace(/(?:没有|没|无需|不用|不必|不需要|不想|不要|不)(?:再|了)?(?:摔倒|头晕|胸痛|求助|叫人|需要帮助|不舒服)/g,'');
   if(/救命|救我|帮帮我|[我俺]不舒服|[我俺]不好受|胸痛|头晕|摔倒|[我俺](?:刚才|刚刚)?摔(?:了|着|跤)|起不来|(?<![不没无])需要帮助|帮我叫人|(?:我要|请|帮我|快|需要|紧急)求助|求助(?:啊|呀|吧)?$|快叫救护车/.test(distress)&&!/^什么是求助[？?]?$/.test(t)){
     if(s.urgent&&s.phase!=='done')return speak('求助已在跟进，请注意安全。',resumeTalk);
     return send('help');
   }
   const kind=Care14.classify(t);
   if(kind){
     $('#heard84').textContent='';$('#heard84').hidden=true;
     clearRisk();
     const warn=Care14.warning(kind);
     if(!['daily','done'].includes(s.phase)){
       if(!box.open)reveal(true);
       return speak(warn+(s.urgent?'家人端还有紧急提醒。':Care14.risk(s)?'孩子那边已有提醒。':'请先联系家人。'),resumeTalk);
     }
     if(Care14.refuses(t)){if(!box.open)reveal(true);return speak(warn+'这次不提醒孩子。',resumeTalk)}
     if(enabled(riskKey))return shareRisk(kind);
     if(!box.open)reveal(true);
     riskPending=kind;$('#confirm14').hidden=false;
     return speak(warn+'要提醒孩子吗？',resumeTalk);
   }
   if(riskPending){
     if(Care14.refuses(t)||/^(?:不用了?|不需要|先不用|不用啦|不|别了|不要了?|算了|取消)$/.test(t))return declineRisk();
     if(Care14.agrees(t)||/^(?:确认提醒|提醒吧|好吧|好的|好|是的|行|可以|通知吧|需要|要)$/.test(t))return shareRisk(riskPending);
     if(silent){rolling=false;return speak('您可以说“提醒孩子”或“先不用”。',resumeTalk)}
     clearRisk();
   }
   if(/验证码|银行.{0,3}密码|安全账[户号]|诈骗电话|可疑电话|转账|共享屏幕|屏幕共享|[0-9]{6,}/.test(t)){
     $('#heard84').textContent='';$('#heard84').hidden=true;
     return speak('先核实对方身份，别透露密码和验证码。',resumeTalk);
   }
   const dest=t.match(/儿子|女儿|闺女|儿女|家人|孩子|子女/);
   const neg=/别(给|打|找|联系)|不要|不用|不想|没让|不打|不需要|先不/.test(t);
   const intent=/(?:打(?:个)?电话|拨打|打给|打个电话给|打给我|呼叫)/.test(t)?'call':/留言|捎个话|留句话/.test(t)?'letter':'';
   const request=t.replace(/^(?:小安)?(?:麻烦你|请你|能不能|可以|请|我想要|我想|帮我|替我|我要|我想请你)*/,'').replace(/(?:一下|好吗|吧|吗|行吗|好不好|[?？])+$/,'');
   const contact=/^(?:给|跟|和|向)?(?:我|我的)?(?:儿子|女儿|闺女|孩子|家人|子女|儿女)(?:打(?:个)?电话|通(?:个)?电话|留言|捎个话|留句话|说说话|聊聊天|说话)$/.test(request)
     ||/^(?:找找?|联系|呼叫|拨打|打给|打个?电话给|留言给)(?:一下)?(?:我|我的)?(?:儿子|女儿|闺女|孩子|家人|子女|儿女)(?:的电话)?$/.test(request);
   if(!neg&&!silent&&(contact||request===dest?.[0]||/^(?:打个?电话|留言|找家人)$/.test(request))){
     pause();hideTalk();
     if(intent)$(intent==='letter'?'#open84':'#daughter84').click();
     else $('#find11').click();
     return;
   }
   const localSafe=/^(?:哎呀|哎|诶|唉|嗯|啊|小安){0,3}(?:俺|我)?(?:身体|身上)?(?:没事儿?|没啥事儿?|木事儿?|没啥问题|平安|挺好的?|很好|好好的|好着|好得很|好得嘞|好哩|挺得劲儿?)(?:了|啊|呀|嘞|呢|哩|咧|勒|哟|啦|着呢)?(?:(?:你|您)?(?:不用担心|别担心|放心吧|甭担心))?$/.test(t);
   const natural=/^(?:我|俺)?没事儿?(?:了|啊)?(?:我|俺)?(?:今天|今儿[各个]?)?(?:起晚了|睡了个懒觉)(?:一会儿?就去烧水)?$/.test(t);
   if(s.phase!=='done'&&!s.urgent&&!s.answer&&s.scene==='morning'&&(localSafe||natural||
      /^(?:(?:我|俺)?(?:今天|今儿个)?起晚了)?(?:我|俺)?(?:没事儿?|平安|很好|挺好的?|好得很|睡得很好|好着哩)(?:啊|啦|了)?(?:闺女)?(?:别担心)?$/.test(t))){
     return send('reply',localSafe?'我没事':text).then(ok=>{if(ok===false&&state?.phase==='ask')speak('我还没确认清楚，您再说一遍吧。',resumeTalk)});
   }
   if(/现在几点|几点了|^几点|现在时间|星期几|几号|今天几月/.test(t))return speak('现在是'+new Date().toLocaleString('zh-CN',{month:'long',day:'numeric',weekday:'long',hour:'2-digit',minute:'2-digit'}),resumeTalk);
   if(s.phase==='ask'&&!again&&mode!=='off'&&!box.open){
     again=true;return speak('没听清，您现在还好吗？',()=>listen('once'));
   }
   if(s.phase==='ask'&&again&&!box.open&&mode!=='off')return speak('没听清，您可以再和小安说一遍。',idle);
   if(s.phase==='ask'||s.urgent&&s.phase!=='done'||silent){
     if(silent)rolling=false;
     return speak(silent?'我没听清，您再说一遍吧。':s.phase==='ask'?'您现在平安吗？请直接告诉我。':'家人端有紧急提醒，您也可以说“找家人”。',resumeTalk);
   }
   chat(text,t);
 }
 function greet(){
   pause();
   if(state?.backend15?.speaker){
     $('.elder .copy8 h1').textContent='王奶奶，今儿个过得咋样呀？';
     $('.elder .copy8 p').textContent='等小安说完，直接回答就好。';
     return;
   }
   const line='王奶奶，早上好！今天睡得怎么样？';
   $('.elder .copy8 h1').textContent=window.Pack13?.caption(line,accent)||line;
   speak(line,()=>mode==='off'?idle():listen('once'));
 }
 function bind(s,commit){
   state=s;send=commit;
   if(inCall)return;
   if(s.phase==='ask'&&s.backend15?.speaker){
      greet();return;
   }
   if(s.phase==='ask'){document.querySelector('.elder .copy8 p').textContent=mode==='off'?'点小安回答我吧。':'您直接说就好。';greet();return}
   if(s.phase!=='done'&&(Care14.alarm(s)||Care14.risk(s)&&!s.urgent&&s.phase==='notified')){
     speak(document.querySelector('.elder h1').textContent,idle,true);return;
   }
   if(s.phase==='done'&&s.outcome==='safe'&&!s.backend15?.speaker)speak('收到了，您没事就好。',idle);
   else if(s.urgent&&s.phase!=='done'&&s.trail.at(-1)[1]==='help')speak('家人端已有求助提醒',idle);
   else idle();
 }
 $('#prefs11').onclick=()=>{
   pause();
   sheet.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
   sheet.querySelector('[data-accent=henan]').disabled=!window.Pack13?.hasHenan;
   reflectConsent();$('#saved14').textContent='';paintAccent();sheet.showModal();sheet.scrollTop=0;
 };
 function paintAccent(){
   sheet.querySelectorAll('[data-accent]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.accent===accent));
 }
 sheet.querySelectorAll('[data-accent]').forEach(b=>b.onclick=()=>{
    pause();accent=b.dataset.accent;localStorage.accent13=accent;paintAccent();
 });
 $('#sample13').onclick=()=>{pause();speak('王奶奶，早上好！今天睡得怎么样？',null,true)};
 sheet.oncancel=()=>{pause();sheet.close();idle()};
 sheet.querySelectorAll('[data-mode]').forEach(b=>b.onclick=async()=>{
   pause();mode=b.dataset.mode;sheet.close();
   if(mode==='off'){if(state.phase==='ask')document.querySelector('.elder .copy8 p').textContent='点小安回答我吧。';return idle()}
   const t=epoch;
   try{
     show('正在准备本机语音…');
     const stream=await navigator.mediaDevices.getUserMedia({audio:true});
     stream.getTracks().forEach(tr=>tr.stop());
     if(!valid(t))return;
     await decode(new Uint8Array(),t);
     if(valid(t)){if(state.phase==='ask'){document.querySelector('.elder .copy8 p').textContent='您直接说就好。';greet()}else idle()}
   }catch{problem(t)}
 });
 $('#return11').onclick=()=>{pause();sheet.close();idle()};
 function reveal(mic){
   clearRisk();input.value='';$('#heard84').textContent='';$('#heard84').hidden=true;
   if(!box.open)box.showModal();
   rolling=mic&&offline;typing(!offline);phase(offline?'quiet':'typed');
   $('#help13').hidden=state.urgent&&state.phase!=='done';
   show(state.phase==='ask'?'您现在还好吗？':state.urgent&&state.phase!=='done'?'家人端有紧急提醒。':'我在呢，您想聊点什么？');
 }
 function open(){
   if(!state||!panelVisible||inCall)return;
   pause();reveal(true);listen('conversation');
 }
 function close(){pause();hideTalk();idle()}
 $('#leave84').onclick=close;box.oncancel=e=>{e.preventDefault();close()};
 $('#help13').onclick=()=>{pause();hideTalk();send('help')};
 $('#listen84').onclick=()=>{
   if(media||box.dataset.phase==='waiting'){pause();rolling=false;phase('quiet');return}
   rolling=true;listen('conversation')
 };
 $('#type13').onclick=()=>{pause();typing(true)};
 $('#toVoice13').onclick=()=>{typing(false);rolling=true;listen('conversation')};
 $('#clear12').onclick=()=>{pause();conversation=[];reveal(false);phase('quiet','已清空对话，收音已停')};
 $('#talk84 form').onsubmit=e=>{e.preventDefault();if(input.value.trim())answer(input.value.trim());input.value=''};
 document.addEventListener('visibilitychange',()=>{
   updateFocus()
 });

 function updateFocus(){
   if(!panelVisible||document.hidden){pause();rolling=false;phase(keyboard?'typed':'quiet','已暂停收音')}
   else if(state&&!inCall&&!document.querySelector('dialog[open]')){
     if(state.phase==='ask')greet();else idle()
   }
 }
 function setVisible(visible){
   if(visible===panelVisible)return;
   panelVisible=visible;updateFocus()
 }
 window.addEventListener('pagehide',pause);
 document.addEventListener('close',e=>{
   if(state&&mode==='wake'&&!document.hidden&&!document.querySelector('dialog[open]')&&!media&&!greeting&&['inbox84','family11','voice84'].includes(e.target.id))idle();
 },true);
 function welcome(){
   if(!['daily','done'].includes(state?.phase)||box.open||inCall||document.hidden||sheet.open)return;
   pause();speak('回来啦？快坐这儿歇歇脚。',idle);
 }
 return {open,welcome,setVisible,resume,closeForCall,close:reset,reset,bind,pause,isOpen:()=>box.open};
})();
