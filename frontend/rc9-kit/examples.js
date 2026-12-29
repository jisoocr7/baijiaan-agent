import * as api from "./baijiaanApi.js";

export async function pair(role, contact) {
  const code = await api.issueMemberInvite(role, contact, location.origin);
  const client = api.createMemberClient();
  await client.exchange(code.code);
  return client;
}

// 演示台专用。正式页面只把各自的配对码交给对应的独立客户端。
export async function runExample(progress) {
  const room=await api.getDemoSession(location.origin);
  if (!room.silent || room.competition?.enabled || room.snapshot.active_alert)
    throw Error("请使用全新的静默演示家庭");
  const child=await pair("child"), elder=await pair("elder");
  const li=await pair("helper","li"), zhang=await pair("helper","zhang");
  const stop=await new Promise((resolve,reject)=>{
    const t=setTimeout(()=>reject(Error("订阅超时")),8000);
    const off=elder.watchConversations(f=>{
      if(f.kind==="snapshot"){clearTimeout(t);resolve(off);}
    });
  });
  const id=()=>crypto.randomUUID();
  const send=(client,text)=>client.send("family",{type:"text",text,assist_id:null,client_message_id:id()});
  const action=(client,a,action,result)=>client.assistAction(a.assist_id,
    {action,result,expected_version:a.version,client_action_id:id()});
  try {
    progress("四位成员已配对，老人端已订阅");
    await send(child,"妈，吃过早饭了吗？");
    await send(elder,"吃过了，刚在阳台浇花。");
    const letters=await child.messages("family");
    if (letters.items.length!==2) throw Error("留言核对失败");
    progress("母女互发两条留言");
    const {active_alert:a}=await api.triggerScenario("morning_anomaly_no_reply",undefined,location.origin);
    const missed=await child.childAction(a.alert_id,{action:"callback_no_answer",
      expected_version:a.version,client_action_id:id()});
    const invite=(contact_id,expected_version)=>child.startAssist(a.alert_id,
      {contact_id,expected_version,client_action_id:id()});
    const first=await invite("li",missed.alert.version);
    const refused=await action(li,first,"neighbor_unavailable");
    progress("李阿姨暂时无法前往，家庭提醒继续");
    const second=await invite("zhang",refused.alert_version);
    const accepted=await action(zhang,second,"neighbor_accepted");
    const arrived=await action(zhang,accepted,"neighbor_arrived");
    const feedback=await action(zhang,arrived,"submit_feedback","person_ok");
    if((await child.detail(a.alert_id)).resolved) throw Error("提前结案");
    progress("张叔叔到场反馈，等待家属核实");
    await child.confirmResolution(a.alert_id,"safe",feedback.alert_version,id());
    const detail=await child.detail(a.alert_id);
    if(detail.outcome!=="safe" || detail.assists.map(x=>x.result).join()!=="declined,family_confirmed")
      throw Error("协助归档核对失败");
    progress("家属核实后结案，同一事件保留两次协助");
    return detail;
  } finally {
    stop();
    await Promise.all([child,elder,li,zhang].map(c=>c.logout()));
  }
}
