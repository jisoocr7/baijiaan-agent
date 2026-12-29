const page=location;export const DEFAULT_BASE_URL = location.origin;
export const DEFAULT_USER_ID = "elder_001";

// Each tab owns an isolated synthetic household. Never put real home credentials here.
let session, pairedOrigin, manual = false;
export function useDemoSession(key) {
  if (typeof key !== "string" || !/^[0-9a-f]{32}$/.test(key)) throw new Error("无效演示会话");
  session = key;
  pairedOrigin = undefined;
  manual = true;
}
function demoSession(baseUrl = DEFAULT_BASE_URL) {
  if (pairedOrigin && new URL(baseUrl).origin !== pairedOrigin) {
    throw new Error("请使用手动配对时的服务地址");
  }
  if (!session) {
    session = Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2,"0")).join("");
  }
  return session;
}

async function request(path, options = {}, baseUrl = DEFAULT_BASE_URL) {
  const url = `${baseUrl.replace(/\/$/, "")}${path}`;
  const res = await fetch(url, {
    ...options,
    redirect: "error",
    cache: "no-store",
    headers: {
      "X-BaiJiaAn-Demo": demoSession(baseUrl),
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    if (options.headers?.["X-BaiJiaAn-Operator"]) throw new Error(`比赛授权请求失败 HTTP ${res.status}`);
    const text = await res.text().catch(() => "");
    throw new Error(`HTTP ${res.status}: ${text || res.statusText}`);
  }
  return res.json();
}

/** 1. 检查云端服务与 openJiuwen 运行状态 */
export function getHealth(baseUrl = DEFAULT_BASE_URL) {
  return request("/health", { method: "GET" }, baseUrl);
}

/** 2. 获取首页全量快照（老人信息、设备上报和数据来源、当前告警时间线、AgentTrace、省Token指标、隐私开关） */
export function getDashboard(userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  return request(`/api/v1/dashboard/${encodeURIComponent(userId)}`, { method: "GET" }, baseUrl);
}

/** 3. 获取 7 个复赛内置演示场景列表（供“功能演示”页自动渲染按钮） */
export function getScenarios(baseUrl = DEFAULT_BASE_URL) {
  return request("/api/v1/scenarios", { method: "GET" }, baseUrl);
}

/** 4. 一键触发指定演示场景（普通演示静默，联动结果以通知回执为准） */
export function triggerScenario(scenarioId, userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  return request(
    `/api/v1/scenarios/${encodeURIComponent(scenarioId)}/trigger?user_id=${encodeURIComponent(userId)}`,
    { method: "POST", body: JSON.stringify({}) },
    baseUrl
  );
}

/** 5. 老人语音/快捷回复（如“我今天起晚了，好着呢” → 自动撤警并写回作息记忆） */
export function sendElderReply(alertId, replyText, channel = "web_sim", userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  return request(
    `/api/v1/alerts/${encodeURIComponent(alertId)}/elder-reply?user_id=${encodeURIComponent(userId)}`,
    { method: "POST", body: JSON.stringify({ reply_text: replyText, channel }) },
    baseUrl
  );
}

/** 6. 子女端操作：动作枚举见接口契约 */
export function sendChildAction(alertId, action, note = "", userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  return request(
    `/api/v1/alerts/${encodeURIComponent(alertId)}/child-action?user_id=${encodeURIComponent(userId)}`,
    { method: "POST", body: JSON.stringify({ action, note }) },
    baseUrl
  );
}

/** 7. 获取“每周简报”与长期记忆列表 */
export function getWeeklyReport(userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  return request(`/api/v1/weekly-report/${encodeURIComponent(userId)}`, { method: "GET" }, baseUrl);
}

/** 8. 查看 / 删除单条长期记忆（隐私可删除卖点） */
export function listMemories(userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  return request(`/api/v1/memory/${encodeURIComponent(userId)}`, { method: "GET" }, baseUrl);
}

export function deleteMemory(memId, userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  return request(
    `/api/v1/memory/${encodeURIComponent(userId)}/${encodeURIComponent(memId)}`,
    { method: "DELETE" },
    baseUrl
  );
}

/** 9. 更新“守护设置”隐私授权开关 */
export function updateConsent(patch, userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  return request(
    `/api/v1/consent/${encodeURIComponent(userId)}`,
    { method: "PATCH", body: JSON.stringify(patch) },
    baseUrl
  );
}

/** 10. 查看实时省 Token 指标与限流余量 */
export function getMetrics(baseUrl = DEFAULT_BASE_URL) {
  return request("/api/v1/metrics", { method: "GET" }, baseUrl);
}

/** 11. 一键重置演示瞬态告警与设备状态（方便反复录屏演示） */
export function resetDemo(userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  return request(
    `/api/v1/demo/reset?user_id=${encodeURIComponent(userId)}`,
    { method: "POST", body: JSON.stringify({}) },
    baseUrl
  );
}

/**
 * 12A. 最省事的实时刷新方式：每 3 秒轮询一次首页快照（返回停止函数）
 */
export function startDashboardPolling(onData, onError, intervalMs = 3000, userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  let stopped = false;
  async function tick() {
    if (stopped) return;
    try {
      const data = await getDashboard(userId, baseUrl);
      if (!stopped && onData) onData(data);
    } catch (err) {
      if (!stopped && onError) onError(err);
    }
  }
  tick();
  const timer = setInterval(tick, intervalMs);
  return () => {
    stopped = true;
    clearInterval(timer);
  };
}

/**
 * 12B. WebSocket 实时事件推送流（可选，支持断线监听）
 */
export function connectEventsSocket(onMessage, userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  const wsBase = baseUrl.replace(/^http/i, "ws").replace(/\/$/, "");
  const key = demoSession(baseUrl);
  const ws = new WebSocket(`${wsBase}/ws/events/${encodeURIComponent(userId)}`, "bja.demo.v1");
  ws.addEventListener("open", () => ws.send(key), { once: true });
  ws.onmessage = (evt) => {
    let frame;
    try { frame = JSON.parse(evt.data); } catch { return; }
    onMessage?.(frame);
  };
  return ws;
}

// 同源三端显式调用，普通演示仍保持标签页隔离。只保存临时演示凭据。
const roomName = base => "bja.demo.v1." + new URL(base).origin;
export async function joinDemoSession(baseUrl = DEFAULT_BASE_URL) {
  if (manual) return getDemoSession(baseUrl);
  const name = roomName(baseUrl);
  const prepare = async () => {
    if (manual) return;
    let room;
    try { room = JSON.parse(localStorage.getItem(name)); } catch {}
    if (room?.expires > Date.now() && typeof room.key === "string" && /^[0-9a-f]{32}$/.test(room.key)) {
      session = room.key;
    } else {
      session = undefined;
      localStorage.setItem(name, JSON.stringify({key: demoSession(), expires: Date.now() + 7200000}));
    }
  };
  if (globalThis.navigator?.locks) await navigator.locks.request(name, prepare);
  else await prepare();
  return getDemoSession(baseUrl);
}

// 手动配对只在当前页内存生效。切换家庭前先停止 watchDemo，再重新订阅。
export function pairDemoSession(key, baseUrl = DEFAULT_BASE_URL) {
  const origin = new URL(baseUrl).origin;
  useDemoSession(key);
  pairedOrigin = origin;
  return getDemoSession(baseUrl);
}

export function getDemoSession(baseUrl = DEFAULT_BASE_URL) {
  return request("/api/v1/demo/session", {method: "POST"}, baseUrl);
}

export function getDemoNotifications(alertId, baseUrl = DEFAULT_BASE_URL) {
  const query = alertId ? "?alert_id=" + encodeURIComponent(alertId) : "";
  return request("/api/v1/demo/notifications" + query, {method: "GET"}, baseUrl);
}

function trustedTransport(url) {
  return url.protocol === "https:" ||
    (url.protocol === "http:" && ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname));
}

// 操作员凭据只用于当前请求，不写入本地存储、URL 或 WebSocket。
async function setCompetition(action, operator, baseUrl) {
  if (!manual) throw new Error("请先手动配对比赛家庭");
  const target = new URL(baseUrl);
  if (!trustedTransport(target) || (page && !trustedTransport(page)) ||
      target.username || target.password || target.search || target.hash) {
    throw new Error("比赛授权仅允许 HTTPS 或本机访问");
  }
  if (typeof operator !== "string" || !/^[\x21-\x7e]{32,256}$/.test(operator)) {
    throw new Error("请输入有效的操作员凭据");
  }
  return request("/api/v1/demo/competition/" + action, {
    method: "POST", headers: {"X-BaiJiaAn-Operator": operator}
  }, baseUrl);
}

export function activateCompetition(operator, baseUrl = DEFAULT_BASE_URL) {
  return setCompetition("activate", operator, baseUrl);
}

export function deactivateCompetition(operator, baseUrl = DEFAULT_BASE_URL) {
  return setCompetition("deactivate", operator, baseUrl);
}

// 先关闭订阅，再退出并关闭其余演示页面。不会删除服务器上的家庭数据。
export function leaveDemoSession(baseUrl = DEFAULT_BASE_URL) {
  const name = roomName(baseUrl);
  try {
    if (!manual && JSON.parse(localStorage.getItem(name))?.key === session) localStorage.removeItem(name);
  } catch {}
  session = undefined;
  pairedOrigin = undefined;
  manual = false;
}

export function startInteractive(accelerated = true, baseUrl = DEFAULT_BASE_URL) {
  return request("/api/v1/demo/interactive/start?accelerated=" + Boolean(accelerated),
    {method: "POST"}, baseUrl);
}

export function sendSOS(baseUrl = DEFAULT_BASE_URL) {
  return request("/api/v1/events", {method: "POST", body: JSON.stringify({
    source: "web_sim", type: "sos_button", payload: {}
  })}, baseUrl);
}

export function getDemoTrace(alertId, baseUrl = DEFAULT_BASE_URL) {
  return request("/api/v1/demo/trace/" + encodeURIComponent(alertId), {method: "GET"}, baseUrl);
}

// 显式查询连接器统计；不把内部工具调用冒充 MCP 通信。
export function inspectMcp(alertId, baseUrl = DEFAULT_BASE_URL) {
  return request("/mcp", {
    method: "POST", headers: {"X-BaiJiaAn-Alert": alertId},
    body: JSON.stringify({jsonrpc: "2.0", id: 1, method: "tools/call",
      params: {name: "get_iot_routing_metrics", arguments: {}}})
  }, baseUrl);
}

export function getCaseHistory(baseUrl = DEFAULT_BASE_URL) {
  return request("/api/v1/history/elder_001", {method: "GET"}, baseUrl);
}

export function confirmResolution(alertId, outcome, baseUrl = DEFAULT_BASE_URL) {
  return request("/api/v1/alerts/" + encodeURIComponent(alertId) + "/child-action",
    {method: "POST", body: JSON.stringify({action: "confirm_resolution", outcome})}, baseUrl);
}

// 所有端都可订阅，只有老人端传入 onVoice。重连快照只恢复界面，不重播旧问候。
export function watchDemo(onFrame, {onVoice, onStatus, onNotification, onCompetition, baseUrl = DEFAULT_BASE_URL} = {}) {
  const key = demoSession(baseUrl);
  let socket, retry, closed = false, delay = 500;
  const seen = new Set();
  function connect() {
    if (closed || key !== session) return;
    socket = connectEventsSocket(frame => {
      if (closed || key !== session) return;
      const view = frame.interaction ?? frame.data?.interaction;
      if (frame.kind === "notification" && frame.notification) onNotification?.(frame.notification);
      if (frame.kind === "competition") onCompetition?.(frame.silent, frame.competition);
      onFrame?.(frame, view);
      const id = view?.utterance_id;
      if (!id || !onVoice || seen.has(id) || !frame.voice_tts_text) return;
      seen.add(id);
      if (seen.size > 128) seen.delete(seen.values().next().value);
      onVoice(view.voice_tts_text, view);
    }, DEFAULT_USER_ID, baseUrl);
    socket.addEventListener("open", () => { delay = 500; onStatus?.("online"); });
    socket.addEventListener("close", event => {
      if (closed || key !== session) return;
      if (event.code === 1008) { onStatus?.("unauthorized"); return; }
      onStatus?.("reconnecting");
      retry = setTimeout(connect, delay);
      delay = Math.min(delay * 2, 10000);
    });
  }
  connect();
  return () => { closed = true; clearTimeout(retry); socket?.close(); };
}

// RC3: standalone MCP examples, with no household data in the arguments.
export async function runDemoTool(name) {
  const args = {
    route_iot_event: {subject_id:'demo_site',device_id:'sample_co',source:'ha.safety_alarm',event_type:'co_alarm',payload:{},is_real_hardware:false},
    check_sensor_health: {device_id:'sample_offline',numeric_value:0,online:false},
    get_iot_routing_metrics: {}
  };
  if(!Object.hasOwn(args,name))throw Error('Unknown tool');
  const rpc=async(method,params,id)=>{
    const reply=await request('/mcp',{method:'POST',body:JSON.stringify({jsonrpc:'2.0',id,method,params})});
    if(!reply.result||reply.error||reply.result.isError)throw Error('MCP call failed');
    return reply.result;
  };
  const catalog=await rpc('tools/list',{},1);
  if(!catalog.tools.some(t=>t.name===name))throw Error('Tool unavailable');
  return (await rpc('tools/call',{name,arguments:args[name]},2)).structuredContent;
}
