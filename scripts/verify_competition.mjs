/** Node 22+. Public probes only join fresh synthetic sessions and read notification state. */
import assert from "node:assert/strict";

const newKey = () => crypto.randomUUID().replaceAll("-", "");
const sessionPath = "/api/v1/demo/session";
const noticePath = "/api/v1/demo/notifications";

async function probe(base) {
  const {origin} = new URL(base);
  assert.ok(base === origin || base === origin + "/");
  const realFetch = globalThis.fetch;
  globalThis.fetch = (url, options) => {
    // A future SDK change must not turn a read-only probe into a real group notification.
    const allowed = (url === origin + sessionPath && options.method === "POST") ||
      (url === origin + noticePath && options.method === "GET");
    assert.ok(allowed && !options.body && options.redirect === "error");
    assert.ok(!new Headers(options.headers).has("X-BaiJiaAn-Operator"));
    return realFetch(url, {...options, signal: AbortSignal.timeout(15000)});
  };
  const api = await import("../frontend/baijiaanApi.js");
  const firstKey = newKey();
  const first = await api.pairDemoSession(firstKey, base);
  assert.ok(first.session_id && first.session_id !== firstKey && first.snapshot);
  const repeated = await api.joinDemoSession(base);
  assert.ok(first.session_id === repeated.session_id);
  const state = await api.getDemoNotifications(undefined, base);
  const other = await api.pairDemoSession(newKey(), base);
  assert.ok(other.session_id && first.session_id !== other.session_id);
  const otherState = await api.getDemoNotifications(undefined, base);
  for (const view of [first, repeated, state, other, otherState]) {
    assert.ok(view.silent === true && view.competition.enabled === false);
    assert.ok(typeof view.competition.configured === "boolean");
    assert.ok("expires_at" in view.competition && "group_label" in view.competition);
  }
  assert.ok(state.notification === null && otherState.notification === null);
  console.log("PASS pairing, separate households, default silent, inactive, empty receipts");
}

async function selfTest() {
  // All operator actions, WS events and delivery statuses below are simulated locally.
  const base = "https://example.invalid";
  globalThis.location = new URL(base + "/demo/");
  const storage = new Map();
  Object.defineProperty(globalThis, "localStorage", {value: {
    getItem: name => storage.get(name), setItem: (name, value) => storage.set(name, value),
    removeItem: name => storage.delete(name)
  }});
  let socket;
  globalThis.WebSocket = class extends EventTarget {
    constructor(url, protocol) { super(); socket = this; this.url = url; this.protocol = protocol; }
    send(data) { this.data = data; }
    close() { this.closed = true; }
  };
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({url, ...options});
    return Response.json({ok: true});
  };
  const api = await import("../frontend/baijiaanApi.js");
  assert.equal(api.DEFAULT_BASE_URL, base);
  const key = newKey(), operator = newKey();
  await api.joinDemoSession();
  const original = calls.at(-1).headers["X-BaiJiaAn-Demo"];
  await assert.rejects(api.activateCompetition(operator), /手动配对/);
  assert.throws(() => api.useDemoSession("invalid"));
  await api.pairDemoSession(key);
  await api.joinDemoSession();
  assert.ok(calls.at(-1).headers["X-BaiJiaAn-Demo"] === key);
  assert.ok(calls.at(-1).url === base + sessionPath);
  await api.getDemoNotifications("event #1");
  assert.equal(calls.at(-1).url, base + noticePath + "?alert_id=event%20%231");
  const before = calls.length;
  await assert.rejects(api.activateCompetition(operator, "http://example.invalid"), /HTTPS/);
  await assert.rejects(api.activateCompetition(operator, "https://other.invalid"), /服务地址/);
  await assert.rejects(api.getDemoSession("http://example.invalid"), /服务地址/);
  assert.throws(() => api.watchDemo(null, {baseUrl: "http://example.invalid"}), /服务地址/);
  await assert.rejects(api.deactivateCompetition(""), /凭据/);
  assert.equal(calls.length, before);
  await api.activateCompetition(operator);
  await api.deactivateCompetition(operator);
  for (const [i, action] of ["activate", "deactivate"].entries()) {
    const call = calls[before + i];
    assert.equal(call.url, base + "/api/v1/demo/competition/" + action);
    assert.ok(call.method === "POST" && !call.body && call.redirect === "error");
    assert.ok(call.headers["X-BaiJiaAn-Operator"] === operator && call.headers["X-BaiJiaAn-Demo"] === key);
  }
  const receipts = [], frames = [], modes = [];
  const stop = api.watchDemo(frame => frames.push(frame), {
    onNotification: n => receipts.push(n),
    onCompetition: (silent, competition) => modes.push([silent, competition.enabled])
  });
  socket.dispatchEvent(new Event("open"));
  assert.equal(socket.url, "wss://example.invalid/ws/events/elder_001");
  assert.ok(socket.protocol === "bja.demo.v1" && socket.data === key);
  for (const enabled of [true, false]) {
    socket.onmessage({data: JSON.stringify({kind: "competition", silent: !enabled, competition: {enabled}})});
  }
  assert.deepEqual(modes, [[false, true], [true, false]]);
  for (const status of ["pending", "sent", "failed", "suppressed"]) {
    const notification = {alert_id: "event", kind: "test", status, feishu_notified: status === "sent"};
    socket.onmessage({data: JSON.stringify({kind: "notification", notification})});
    assert.deepEqual(receipts.at(-1), notification);
  }
  stop();
  assert.ok(socket.closed && frames.length === 6 && receipts.length === 4);
  api.leaveDemoSession();
  await api.joinDemoSession();
  assert.ok(calls.at(-1).headers["X-BaiJiaAn-Demo"] === original);
  for (const secret of [key, operator]) {
    assert.ok(!JSON.stringify([...storage]).includes(secret) && calls.every(c => !c.url.includes(secret)));
  }
  assert.ok(!calls.at(-1).headers["X-BaiJiaAn-Operator"]);
  globalThis.location = new URL("http://example.invalid/demo/");
  const plain = await import("../frontend/baijiaanApi.js?plain");
  assert.equal(plain.DEFAULT_BASE_URL, "http://example.invalid");
  plain.useDemoSession(key);
  await assert.rejects(plain.activateCompetition(operator, base), /HTTPS/);
  console.log("PASS offline SDK pairing, operator guards, same-origin HTTP/HTTPS, WSS, four receipt states");
}

try {
  if (process.argv[2] === "--self-test") await selfTest();
  else await probe(process.argv[2] ?? "http://127.0.0.1:8000");
} catch (error) {
  // Never echo request data, response bodies, pairing values or authorization headers.
  console.error("FAIL competition verification", error.name, error.stack?.match(/verify_competition\.mjs:\d+/)?.[0] ?? "");
  process.exitCode = 1;
}
