// Only risk categories, never caller numbers or transcripts, enter the shared timeline.
const Care14 = (() => {
 const alarms = Object.freeze({co:'一氧化碳', gas:'燃气', smoke:'烟雾'});
 const alarm = s => Object.hasOwn(alarms,s.scene) ? alarms[s.scene] : '';
 const risk = s => ['suspicious','scam'].includes(s.scene);
 const warning = id => id==='suspicious'?'先挂断，别转钱，别说验证码。':'先别转钱，和家人核实一下。';
 const refuses = t => /(?:不想|先不|不用|别|不要|无需|不必|不许|不需要|不能|不准).{0,4}(?:告诉|通知|提醒|联系|打给|找|跟|让|发给|说给|给孩子|给家人)/.test(t);
 const agrees = t => !refuses(t) && /^(?:小安)?(?:请|请你|麻烦你|帮我|快|麻烦|那你|你)?(?:通知|提醒|告诉|请|让|联系)(?:一下)?(?:我|我的)?(?:家人|孩子|子女|女儿|儿子|闺女)(?:帮忙|帮我)?(?:看看|核实|核实一下)?[啊吧呀。！!]*$/.test(t);
 function classify(words) {
   const t=words.normalize('NFKC').replace(/[，。！、,.!\s]/g,'');
   if(/^(?:小安)?(?:如果|假如|要是|什么是|怎么(?:识别|辨别|预防)|哪种是|举个例子)|^(?:诈骗电话|可疑来电|验证码)(?:是啥|是什么|什么意思)|(?:没人|没有人|没有谁|没谁|没有收到|没收到|没接到|没接过|没有接到|没有接过|并非|不是|并没有|没让|没叫|没有让|没有叫)|(?:别|不要|不用|千万别|不能|不要再|不要给.{0,6}|别给.{0,6})(?:转账|汇款|转钱|打钱|说验证码|给验证码|共享屏幕|开屏幕共享)/.test(t))return '';
   if(/(?:可疑|异常|诈骗|涉诈|疑似诈骗|可疑的|骗子的)(?:来电|电话)|(?:来电|电话).{0,3}(?:很可疑|有风险|被标记为诈骗)/.test(t))return 'suspicious';
   const phone=/来电|电话|通话|打给我|客服|对方自称/.test(t);
   const urged=/让我|要我|叫我|找我|问我|问我要|向我|跟我|管我|催我|催着我|索要|催着|要求|对方要|要我的|客服要|叫俺|让俺|要俺/.test(t);
   if(urged&&/验证码|共享屏幕|屏幕共享|共享手机屏幕|短信密码|银行卡密码/.test(t))return 'suspicious';
   if((urged||/催.{0,2}(?:转账|打钱)|有人.{0,6}安全账[户号]/.test(t))&&/转[帐账]|转钱|打钱|汇款|把钱.{0,6}[转打汇]|安全[账帐][户号]|给.{0,6}转.{0,5}钱/.test(t))return phone?'suspicious':'scam';
   return '';
 }
 return Object.freeze({alarm,risk,alarms,warning,classify,refuses,agrees});
})();
if(typeof module!=='undefined')module.exports=Care14;
