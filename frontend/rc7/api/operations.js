// 写入后先刷新服务端快照，禁止并发写入及自动重试。
export function operations(client,{userId,refresh,allowTestSignals=false}){
 if(!userId||typeof refresh!=='function')throw Error('请先配置用户和刷新方法');
 let busy=false;
 const id=x=>{if(typeof x!=='string'||!x.trim())throw Error('缺少标识');return x};
 async function run(name,...args){
  if(busy)throw Error('正在提交，请勿重复操作');
  busy=true;
  try{
   let timer,result;
   try{result=await Promise.race([client[name](...args,...(['startInteractive','sendSOS','confirmResolution'].includes(name)?[]:[userId])),new Promise((_,reject)=>{timer=setTimeout(()=>reject(new DOMException('timeout','TimeoutError')),45000)})])}finally{clearTimeout(timer)}
   if(!result||result.ok===false)throw Error('rejected');
   try{await refresh();return {result,synced:true}}
   catch{return {result,synced:false}}
  }finally{busy=false}
 }
 function test(name,...args){
  if(!allowTestSignals)throw Error('未开启隔离测试环境');
  return run(name,...args);
 }
 return {
  start:fast=>test('startInteractive',fast),
  sos:()=>test('sendSOS'),
  action:(alert,action)=>run('sendChildAction',id(alert),id(action),''),
  resolve:(alert,outcome)=>run('confirmResolution',id(alert),id(outcome)),
  confirm:(alert,note)=>run('sendChildAction',id(alert),'callback_confirmed_safe',id(note)),
  fault:alert=>run('sendChildAction',id(alert),'dismiss','已核对设备'),
  neighbor:(alert,note='')=>run('sendChildAction',id(alert),'request_neighbor_visit',note),
  reply:(alert,text)=>test('sendElderReply',id(alert),id(text),'web_sim'),
  consent:patch=>{
   if(!patch||!Object.keys(patch).length||Object.values(patch).some(v=>typeof v!=='boolean'))throw Error('授权格式不正确');
   return run('updateConsent',patch);
  },
  remove:memory=>run('deleteMemory',id(memory)),
  trigger:scenario=>test('triggerScenario',id(scenario)),
  reset:()=>test('resetDemo')
 };
}
