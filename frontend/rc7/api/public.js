import {getHealth,getMetrics,getScenarios} from './baijiaanApi.js';
const $=id=>document.getElementById(id);
const field=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0?x:'—';
const esc=x=>String(x??'').replace(/[<>"'&]/g,c=>'&#'+c.charCodeAt(0)+';');
const pct=x=>field(x)==='—'?'—':field(x)+'%';
const row=(label,value)=>`<div class="consent"><span>${label}</span><strong>${value}</strong></div>`;
const stamp=()=>new Date().toLocaleString('zh-CN',{hour12:false});
let running=false,timer;
const stored={};
async function update(){
 if(running||document.hidden)return;
 running=true;clearTimeout(timer);$('reload').disabled=true;
 try{
  const results=await Promise.allSettled([getHealth(),getMetrics(),getScenarios()]);
  const errors=[];
  results.forEach((r,i)=>{
   const key=['服务状态','指标','场景'][i],v=r.value;
   if(r.status==='fulfilled'&&v&&v.ok!==false&&[typeof v.status==='string',Number.isFinite(v.total_events),Array.isArray(v.scenarios)][i])stored[i]={v,at:stamp()};
   else errors.push(key);
  });
  const h=stored[0]?.v,m=stored[1]?.v,s=stored[2]?.v;
  $('connection').textContent=errors.length?errors.join('、')+'更新失败。已读取的数据保留原时间，稍后自动重试。':'云端公开数据 · '+stored[1].at;
  $('connection').classList.toggle('failed',errors.length>0);
  $('numbers').innerHTML=m?`<div class="stats">${[['blue','事件总数',field(m.total_events)],['purple','模型调用节省比例',pct(m.llm_saved_pct)],['green','安全拦截次数',field(m.guardrail_blocked)]].map(([tone,k,v])=>`<article class="stat-${tone}"><span>${k}</span><strong>${v}</strong></article>`).join('')}</div><small>指标读取时间 · ${stored[1].at}</small>`:'';
  $('routes').innerHTML=m?[['规则直接处理','rule_fast_path'],['危险紧急直达','urgent_bypass_llm'],['openJiuwen 智能体','openjiuwen_agent']].map(([title,k])=>{
   const n=field(m[k]),p=m.total_events>0&&n!=='—'?Math.round(n/m.total_events*1000)/10:null;
   return row(title,n+' 次 · '+pct(p))+(p===null?'':`<progress max="100" value="${Math.min(p,100)}"></progress>`);
  }).join(''):'暂未取得指标';
  $('quota').innerHTML=(h?row('服务状态',esc(h.status))+row('openJiuwen 版本',esc(h.openjiuwen_version||'—'))+'<small>'+stored[0].at+'</small>':'暂未取得服务状态')+(m?row('模型调用 · 已用 / 当日上限',field(m.quota?.daily_llm_used)+' / '+field(m.quota?.daily_llm_cap))+row('配额日期',esc(m.quota?.date||'—')):'');
  const links=s?.scenarios.filter(x=>typeof x?.scenario_id==='string').map(x=>`<a href="demo.html?scene=${encodeURIComponent(x.scenario_id)}"><small>${esc(x.badge||'守护场景')}　↗</small><strong>${esc(x.title)}</strong><span>${esc(x.description)}</span></a>`).join('');
  if(links!==$('catalog')._links||!links){
   $('catalog').innerHTML=links||'暂无公开场景，请使用顶部离线入口。';$('catalog')._links=links;
  }
  $('catalog').title=stored[2]?.at||'';
 }finally{running=false;$('reload').disabled=false;if(!document.hidden)timer=setTimeout(update,30000)}
}
$('reload').onclick=update;
document.addEventListener('visibilitychange',()=>document.hidden?clearTimeout(timer):update());
update();
