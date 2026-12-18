/**
 * 百家安（BaiJiaAn）前端公网联调 API 轻量封装（零第三方依赖，ES Module）
 *
 * 阿里云公网后端（24h 在线，已开启 CORS 跨域，支持 localhost 直接调用）：
 *   Base URL : http://47.110.151.209:8000
 *   接口文档  : http://47.110.151.209:8000/docs
 */

export const DEFAULT_BASE_URL = "http://47.110.151.209:8000";
export const DEFAULT_USER_ID = "elder_001";

// Each tab owns an isolated synthetic household. Never put real home credentials here.
let session;
export function useDemoSession(key) {
  if (!/^[0-9a-f]{32}$/.test(key)) throw new Error("无效演示会话");
  session = key;
}
function demoSession() {
  if (!session) {
    session = Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2,"0")).join("");
  }
  return session;
}

async function request(path, options = {}, baseUrl = DEFAULT_BASE_URL) {
  const url = `${baseUrl.replace(/\/$/, "")}${path}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      "X-BaiJiaAn-Demo": demoSession(),
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`HTTP ${res.status}: ${text || res.statusText}`);
  }
  return res.json();
}

/** 1. 检查云端服务与 openJiuwen 运行状态 */
export function getHealth(baseUrl = DEFAULT_BASE_URL) {
  return request("/health", { method: "GET" }, baseUrl);
}

/** 2. 获取首页全量快照（老人信息、5个设备实时真机状态、当前告警时间线、AgentTrace、省Token指标、隐私开关） */
export function getDashboard(userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  return request(`/api/v1/dashboard/${encodeURIComponent(userId)}`, { method: "GET" }, baseUrl);
}

/** 3. 获取 7 个复赛内置演示场景列表（供“功能演示”页自动渲染按钮） */
export function getScenarios(baseUrl = DEFAULT_BASE_URL) {
  return request("/api/v1/scenarios", { method: "GET" }, baseUrl);
}

/** 4. 一键触发指定演示场景（真实驱动 openJiuwen 多智能体，演示不外发群通知） */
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

/** 6. 子女端操作：action 可选 "callback_confirmed_safe" | "request_neighbor_visit" | "dismiss" */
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
  const key = demoSession();
  const ws = new WebSocket(`${wsBase}/ws/events/${encodeURIComponent(userId)}`, "bja.demo.v1");
  ws.addEventListener("open", () => ws.send(key), { once: true });
  ws.onmessage = (evt) => {
    try {
      onMessage && onMessage(JSON.parse(evt.data));
    } catch (_) {
      // ignore non-json frames
    }
  };
  return ws;
}
