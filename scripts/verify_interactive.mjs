/** Node 22+, synthetic session only. Never logs request headers or household identifiers. */
import assert from "node:assert/strict";
import {setTimeout as sleep} from "node:timers/promises";
import * as api from "../frontend/baijiaanApi.js";

const base = process.argv[2] ?? "http://127.0.0.1:8000";
const uid = api.DEFAULT_USER_ID;
const key = crypto.randomUUID().replaceAll("-", "");
const headers = {"X-BaiJiaAn-Demo": key};
api.useDemoSession(key);
const join = await fetch(base + "/api/v1/demo/session", {method: "POST", headers});
assert.equal(join.status, 200);
const room = await join.json();
assert.equal(room.silent, true);
assert.equal((await (await fetch(base + "/health?user_id=" + room.session_id)).json()).verification_silent, true);
const frames = [[], [], []];
const voices = [];
const stop = frames.map((list, i) => api.watchDemo(f => list.push(f), {
  baseUrl: base, onVoice: i === 0 ? text => voices.push(text) : undefined
}));
async function until(test) {
  const end = Date.now() + 9000;
  while (!test()) {
    assert.ok(Date.now() < end, "Timed out waiting for WS synchronization");
    await sleep(40);
  }
}
try {
  await until(() => frames.every(a => a[0]?.kind === "snapshot"));
  const start = await api.startInteractive(true, base);
  const id = start.active_alert.alert_id;
  assert.equal(start.active_alert.status, "WAITING_ELDER_REPLY");
  assert.ok(start.active_alert.deadline && !start.feishu_notified);
  await until(() => frames.every(a => a.some(f => f.alert?.alert_id === id)));
  assert.equal(voices.length, 1);
  assert.equal((await api.getDashboard(uid,base)).interaction.interaction_state, "listening");
  const other = {"X-BaiJiaAn-Demo": crypto.randomUUID().replaceAll("-", "")};
  assert.equal((await fetch(base + "/api/v1/demo/trace/" + id, {headers: other})).status, 404);
  await api.inspectMcp(id, base);
  const {steps} = await api.getDemoTrace(id,base);
  assert.ok(steps.some(t => t.source === "workflow"));
  assert.ok(steps.some(t => t.source === "mcp" && t.stage === "get_iot_routing_metrics"));
  assert.ok(steps.every(t => !("detail" in t)));
  const tools = steps.filter(t=>t.source === "internal_tool").flatMap(t=>t.tool_calls);
  if (process.argv.includes("--live")) assert.ok(tools.includes("check_sensor_health"));
  console.log("PASS interactive start, three WS clients, isolated trace, MCP, internal calls", tools.length);
  const reply = text => api.sendElderReply(id, text, "web_sim", uid, base);
  const unknown = await reply("我在呢");
  assert.equal(unknown.is_safe, false);
  assert.equal(unknown.alert.deadline, start.active_alert.deadline);
  const safe = await reply("我今天起晚了，好着呢");
  assert.equal(safe.is_safe, true);
  await until(() => frames.every(a => a.some(f => f.interaction?.interaction_state === "safe")));
  assert.equal(voices.length, 3);
  console.log("PASS ambiguous reply preserves deadline, safe reply and speech dedup");
  const sos = await api.sendSOS(base);
  assert.ok(sos.active_alert.level === 4 && !sos.feishu_notified);
  const aid = sos.active_alert.alert_id;
  const action = name => api.sendChildAction(aid, name, "", uid, base);
  for (const name of ["take_over","callback_no_answer","request_neighbor_visit","neighbor_accepted","neighbor_arrived"]) {
    const r = await action(name);
    assert.ok(r.ok && !r.alert.resolved);
  }
  assert.ok((await api.confirmResolution(aid, "professional", base)).alert.resolved);
  const history = await api.getCaseHistory(base);
  assert.equal(history.pending, 0);
  assert.equal(history.completed, 2);
  assert.deepEqual((await api.getWeeklyReport(uid,base)).cases, history);
  await api.resetDemo(uid, base);
  await until(() => frames.every(a => a.at(-1)?.kind === "reset"));
  console.log("PASS independent SOS, visit, professional handoff, weekly history and reset");
} finally {
  stop.forEach(close => close());
}
