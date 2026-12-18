/** Node 22+ smoke check of the frontend module, using an isolated demo only. */
import assert from "node:assert/strict";
import {once} from "node:events";
import {createHash, randomBytes} from "node:crypto";
import {connectEventsSocket, getDashboard, getHealth, triggerScenario, useDemoSession,
        sendChildAction, resetDemo, DEFAULT_USER_ID} from "../frontend/baijiaanApi.js";

const base = process.argv[2] ?? "http://127.0.0.1:8000";
const key = randomBytes(16).toString("hex");
const uid = "verify_" + createHash("sha256").update(key).digest("hex").slice(0,32);
useDemoSession(key);
assert.equal((await getHealth(base)).status,"ok");
assert.equal((await getDashboard(DEFAULT_USER_ID,base)).elder.user_id,uid);
assert.equal((await (await fetch(base+"/health?user_id="+uid)).json()).verification_silent,true);
const events=[];
const ws=connectEventsSocket(frame=>events.push(frame),DEFAULT_USER_ID,base);
async function waitFor(kind) {
  const start=Date.now();
  while(!events.some(f=>f.kind===kind)) {
    assert(Date.now()-start<10000,"Missing event "+kind);
    await new Promise(resolve=>setTimeout(resolve,25));
  }
  return events.find(f=>f.kind===kind);
}
try {
  await once(ws,"open",{signal:AbortSignal.timeout(8000)});
  assert.equal((await waitFor("snapshot")).data.elder.user_id,uid);
  const result=await triggerScenario("co_emergency_bypass",DEFAULT_USER_ID,base);
  assert.equal(result.feishu_notified,false);
  const alarm=(await waitFor("emergency_alert")).alert;
  assert.equal(alarm.user_id,uid);
  assert.equal(alarm.level,4);
  const ack=await sendChildAction(alarm.alert_id,"callback_confirmed_safe","",DEFAULT_USER_ID,base);
  assert(ack.alert.resolved);
  await waitFor("child_action");
  assert((await resetDemo(DEFAULT_USER_ID,base)).ok);
  console.log("PASS demo client HTTP, WS, L4, silent delivery, acknowledgement and reset");
} finally {
  ws.close();
}
