// Node 22+, no extra packages. Uses synthetic replies only, never starts a microphone.
import {connectXiaozhi} from "./bridge.mjs";
import * as api from "../../frontend/baijiaanApi.js";
import {setTimeout as sleep} from "node:timers/promises";
import assert from "node:assert/strict";

const key=crypto.randomUUID().replaceAll("-","");
const baseUrl=process.argv[2] ?? api.DEFAULT_BASE_URL;
let current, lastPrompt;
const bridge=await connectXiaozhi({
  key,baseUrl,
  play(text,state){ lastPrompt=state.alert_id; console.log("收到待播报文本，状态",state.interaction_state); },
  onState(state){ current=state; },
  onError(error){ console.error(error.message); process.exitCode=1; }
});
async function waitFor(check){
  for(let i=0;i<200;i++){
    if(check()) return;
    await sleep(50);
  }
  throw Error("等待推送超时，请核对 WebSocket 连接");
}
try {
  await waitFor(()=>current?.interaction_state==="idle");
  const start=await api.startInteractive(true,baseUrl);
  const id=start.active_alert.alert_id;
  await waitFor(()=>lastPrompt===id && current.awaiting_reply);
  assert.equal((await bridge.reply(id,"我在呢")).is_safe,false);
  console.log("含糊回复保留问安");
  assert.equal((await bridge.reply(id,"我今天起晚了，好着呢")).is_safe,true);
  await waitFor(()=>current.interaction_state==="safe");
  console.log("确认平安，完成问安");
  const sos=await bridge.sos();
  assert.equal(sos.route,"urgent_bypass_llm");
  assert.equal(sos.active_alert.level,4);
  assert.equal(sos.feishu_notified,false);
  console.log("独立语音求助 L4，静默验证通过");
} finally {
  bridge.close();
  await api.resetDemo(api.DEFAULT_USER_ID,baseUrl);
}
