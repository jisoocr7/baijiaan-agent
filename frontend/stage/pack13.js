// Recordings are exact matches only. No dialect conversion of safety notices.
window.Pack13=(()=>{
 const norm=t=>String(t||'').replace(/[\s，。！？、“”「」,.?!]/gu,'');
 const map=new Map();
 const line=(id,caption,...triggers)=>{
   for(const t of [caption,...triggers])map.set(norm(t),{id,caption});
 };
 line('hello','王奶奶，今儿个过得咋样呀？俺是小安。','王奶奶，早上好！今天睡得怎么样？','我在呢。今天过得怎么样？');
 line('on','哎，小安在这儿哩。','我在，您说。');
 line('thanks','哎，中！小安在这儿哩。','收到了，您没事就好。');
 line('test','王奶奶，咱先演练一遍，您看中不中？');
 line('open','门开啦，您慢点儿走啊。');
 line('close','门关上啦。');
 line('back','回来啦？快坐这儿歇歇脚。');
 const notices=['先挂断，别转钱，别说验证码。','先别转钱，和家人核实一下。','先挂断，别转钱，别说验证码。要提醒孩子吗？','先别转钱，和家人核实一下。要提醒孩子吗？',...['一氧化碳','燃气','烟雾'].map(name=>name+'报警！请立即到安全处求助。')].map(norm);
 const common=['王奶奶，早上好！今天睡得怎么样？','我在，您说。','我在呢，您想聊点什么？','我在呢。今天过得怎么样？','我在这儿陪您呢。您刚才在忙什么呀？','收到了，您没事就好。','没听清，您现在还好吗？','家人端已有求助提醒','我没听清，您再说一遍吧。'];
 return Object.freeze({
  hasHenan:true,
  caption(text,accent){return accent==='henan'?(map.get(norm(text))?.caption||text):text},
  match(text,accent){
   const key=norm(text),phrase=accent==='henan'&&map.get(key);
   const notice=notices.indexOf(key);
   if(notice!==-1)return 'assets/notice14'+notice+'.ogg';
   if(phrase)return phrase.id==='hello'?'assets/greet.ogg':'assets/v13henan'+phrase.id+'.ogg';
   const n=common.findIndex(t=>norm(t)===key);
   return n<0?'':'assets/v13m'+n+'.ogg';
  }
 });
})();
