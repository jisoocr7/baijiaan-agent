(async function(){
 const offline=location.protocol==='file:'||new URLSearchParams(location.search).get('mode')==='offline';
 const load=src=>new Promise((resolve,reject)=>{
  const script=document.createElement('script');script.src=src;script.onload=resolve;script.onerror=reject;document.body.append(script);
 });
 const root=document.querySelector('#app');
 root.textContent='正在载入百家安…';
 await load('xiaoan.js');await load('pages.js');
 if(offline){
  root.innerHTML=shell;
  if(!isDemo&&location.protocol!=='file:'){
   document.querySelectorAll('a[href="index.html"]').forEach(a=>a.href=location.search||'?mode=offline');
  }
  if(isDemo&&location.protocol!=='file:'){
   document.querySelectorAll('a[href$=".html"]').forEach(a=>a.href+='?mode=offline');
   document.querySelector('.version-bar').insertAdjacentHTML('beforeend','<a href="public.html">公开指标 →</a>');
  }
  for(const name of ['mock.js','release.js','workflow.js','app.js'])await load(name);
 }else{
  const layout=document.createElement('template');layout.innerHTML=shell;
  root.replaceChildren(layout.content.querySelector('aside'),document.createElement('main'));
  await import('./api/cloud.js');
 }
})().catch(()=>document.querySelector('#app').textContent='页面未能启动，请刷新或检查本地服务。');
