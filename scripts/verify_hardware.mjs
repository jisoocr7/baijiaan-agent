// Node 22+. Pass the JSONL emitted by tests/c3_logic.cpp as the first argument.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {setTimeout as sleep} from "node:timers/promises";
import * as api from "../frontend/baijiaanApi.js";
import {connectXiaozhi} from "../hardware/xiaozhi_s3/bridge.mjs";

const base=process.argv[3] ?? "http://127.0.0.1:8000";
const key=crypto.randomUUID().replaceAll("-","");
const headers={"X-BaiJiaAn-Demo":key,"Content-Type":"application/json"};
const url=base+"/api/v1/";
const packets=readFileSync(process.argv[2],"utf8").trim().split(/\r?\n/).map(x=>JSON.parse(x));
assert.deepEqual(packets.map(x=>x.type),["door_open","door_open","presence","presence","sos_button","co_alarm"]);
const room=await (await fetch(url+"demo/session",{method:"POST",headers})).json();
assert.equal(room.silent,true);
assert.equal((await (await fetch(base+"/health?user_id="+room.session_id)).json()).verification_silent,true);
assert.equal((await fetch(url+"events",{method:"POST",headers:{"Content-Type":"application/json"},
  body:JSON.stringify(packets[0])})).status,401);
api.useDemoSession(key);
const reset=()=>api.resetDemo(api.DEFAULT_USER_ID,base);
const dash=()=>api.getDashboard(api.DEFAULT_USER_ID,base);
const calls=[], errors=[], views=[];
const bridge=await connectXiaozhi({key,baseUrl:base,onState:v=>views.push(v),
  play:(text,state)=>calls.push([text,state.alert_id]),onError:e=>errors.push(e)});
async function until(fn){
  for(let i=0;i<250;++i){if(fn())return;await sleep(40);}
  throw Error("WS timeout");
}
try{
  await until(()=>views.length>0);
  for (const [i,p] of packets.entries()) {
    if (i===5) {assert.equal(p.payload.is_real_hardware,false);await reset();}
    const response=await fetch(url+"events",{headers,method:"POST",body:JSON.stringify(p)});
    assert.equal(response.status,200);
    const r=await response.json();
    assert.ok(r.ok && !r.feishu_notified);
    const snapshot=await dash();
    if (i<4) {
      const device=snapshot.devices.find(d=>d.device_id===p.payload.device_id);
      assert.equal(device.source_kind,"hardware");
      assert.equal(device.last_event,p.type);
      assert.equal(device.online,i!==3);
      if(i<2) assert.equal(device.last_value,i===0?"已打开":"已关闭");
      if(i===2) assert.ok(device.last_value.includes("45"));
      if(i===3) assert.equal(device.liveness,"offline");
    } else {
      assert.equal(r.route,"urgent_bypass_llm");
      assert.equal(r.active_alert.level,4);
      assert.equal(r.active_alert.category,i===4?"sos":"emergency");
      if(i===5) assert.equal(snapshot.devices.find(d=>d.device_id==="co_alarm").source_kind,"simulated");
    }
    console.log("PASS C3 fixture",i,p.type,r.route);
  }
  await reset();
  const start=await api.startInteractive(true,base);
  const id=start.active_alert.alert_id;
  await until(()=>calls.some(c=>c[0] && c[1]===id));
  await assert.rejects(bridge.reply("expired","我没事"));
  await assert.rejects(bridge.reply(id," "));
  assert.equal((await bridge.reply(id,"我在呢")).is_safe,false);
  assert.equal((await bridge.reply(id,"我今天起晚了，好着呢")).is_safe,true);
  await until(()=>views.at(-1).interaction_state==="safe");
  await reset();
  const sos=await bridge.sos();
  assert.ok(sos.active_alert.level===4 && !sos.feishu_notified && sos.route==="urgent_bypass_llm");
  assert.equal(errors.length,0);
  console.log("PASS S3 adapter: broadcast, stale/empty rejection, ambiguous, safe, independent voice SOS");
} finally {bridge.close();await reset();}
