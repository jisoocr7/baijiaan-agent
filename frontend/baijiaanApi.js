/**
 * 百家安（BaiJiaAn）前端公网联调 API 轻量封装（零第三方依赖，ES Module）
 *
 * 阿里云公网后端（演示服务，支持 localhost 开发来源）：
 *   Base URL : https://47.110.151.209:8000
 *   接口文档  : https://47.110.151.209:8000/docs
 */

// 云端 /demo/ 和 HTTPS 页面默认同源，避免 HTTPS 页面回落到明文 API。
const page = globalThis.location;
export const DEFAULT_BASE_URL = page?.protocol === "https:" ||
  (page?.protocol === "http:" && /^\/(?:demo|lab)(?:\/|$)/.test(page.pathname))
  ? page.origin : "https://47.110.151.209:8000";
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
  return res.status === 204 ? null : res.json();
}

/** 1. 检查云端服务与 openJiuwen 运行状态 */
export function getHealth(baseUrl = DEFAULT_BASE_URL, signal) {
  return request("/health", { method: "GET", signal }, baseUrl);
}

/** 2. 获取首页全量快照（老人信息、设备上报和数据来源、当前告警时间线、AgentTrace、省Token指标、隐私开关） */
export function getDashboard(userId = DEFAULT_USER_ID, baseUrl = DEFAULT_BASE_URL) {
  return request(`/api/v1/dashboard/${encodeURIComponent(userId)}`, { method: "GET" }, baseUrl);
}

/** 3. 获取 7 个复赛内置演示场景列表（供“功能演示”页自动渲染按钮） */
export function getScenarios(baseUrl = DEFAULT_BASE_URL, signal) {
  return request("/api/v1/scenarios", { method: "GET", signal }, baseUrl);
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
export function getMetrics(baseUrl = DEFAULT_BASE_URL, signal) {
  return request("/api/v1/metrics", { method: "GET", signal }, baseUrl);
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

// RC9. Keep the household controller separate from a scoped member.
// Nothing below persists or logs an invitation, bearer token or recording.
function memberOrigin(base) {
  const u = new URL(base);
  if (u.origin !== globalThis.location?.origin ||
      !(u.protocol === "https:" || ["localhost","127.0.0.1","[::1]"].includes(u.hostname))) {
    throw Error("请使用同源 HTTPS 或本机联调页");
  }
  return u.origin;
}

export function issueMemberInvite(role, contact_id, base = location.origin) {
  return request("/api/v1/session/invites", {
    method: "POST", body: JSON.stringify({role,contact_id})
  }, memberOrigin(base));
}

export function revokeMember(id, base = location.origin) {
  return request("/api/v1/session/members/" + encodeURIComponent(id), {method:"DELETE"}, memberOrigin(base));
}

export function createMemberClient(base = location.origin) {
  const origin = memberOrigin(base);
  const esc = encodeURIComponent;
  let token, identity;
  const subscriptions = new Set();
  const reset = () => {
    for (const stop of subscriptions) stop();
    token = identity = undefined;
  };

  async function call(path, data, binary = false, exchange = false) {
    const current = token;
    if (!exchange && !current) throw Object.assign(Error("请先配对"), {status:401});
    const headers = exchange ? {} : {Authorization:"Bearer " + current};
    const multipart = data instanceof FormData;
    if (!multipart && data !== undefined) headers["Content-Type"]="application/json";
    const res = await fetch(origin + "/api/v1/" + path, {
      method:data === undefined ? "GET" : "POST", headers,
      body:multipart ? data : JSON.stringify(data), cache:"no-store",
      credentials:"omit", redirect:"error", referrerPolicy:"no-referrer"
    });
    const body = res.status === 204 ? null : binary && res.ok ? await res.blob() :
      await res.json().catch(() => ({}));
    if (!exchange && current !== token) throw Object.assign(Error("成员已切换"), {status:409});
    if (!res.ok || body?.ok === false) {
      if (!exchange && res.status===401) reset();
      const text=body?.message || (typeof body?.detail==="string" ? body.detail : "请核对输入或重新配对");
      throw Object.assign(Error(text),{status:res.status,code:body?.code,current:body?.current,
        retryable:res.status===429 || res.status>=500});
    }
    return body;
  }

  const conversations=()=>call("conversations");
  const url = cid => "conversations/" + esc(cid);
  const messages = (cid,params={}) => call(url(cid)+"/messages?"+new URLSearchParams(params));
  const interaction=()=>call("session/interaction");
  const send=(cid,data)=>call(url(cid)+"/messages",data);
  const childAction=(id,body)=>call("alerts/"+esc(id)+"/child-action",body);

  // Replay never triggers a speaker. Track IDs separately for the optimistic HTTP response.
  function watchConversations(onFrame, onStatus=()=>{}, initialSeq={}) {
    if (!token) throw Error("请先配对");
    const seq=new Map(Object.entries(initialSeq)), versions=new Map();
    let ws, stopped=false, retry, delay=350;
    function stop() {
      stopped=true; clearTimeout(retry); subscriptions.delete(stop); ws?.close();
    }
    function connect() {
      if (stopped) return;
      const socket=ws=new WebSocket(origin.replace(/^http/,"ws")+"/ws/conversations");
      let pending=Promise.resolve();
      const valid=()=>!stopped && socket===ws && socket.readyState===1;
      function emit(f) {
        if (!valid()) return;
        if (f.kind==="message_created") {
          if (f.seq <= (seq.get(f.conversation_id) || 0)) return;
          seq.set(f.conversation_id,f.seq);
        } else if (f.kind==="assist_updated" || f.kind==="assist_closed") {
          if (f.version <= (versions.get(f.assist_id)||0)) return;
          versions.set(f.assist_id,f.version);
        }
        onFrame(f);
      }
      async function fill(cid) {
        let more;
        do {
          const page=await messages(cid,{after_seq:seq.get(cid)||0,limit:100});
          if (!valid()) return;
          seq.set(cid,Math.max(seq.get(cid)||0,page.cleared_through_seq||0));
          for (const m of page.items) emit({kind:"message_created",conversation_id:cid,
            seq:m.seq,message:m,replay:true,assist_id:m.assist_id});
          more=page.has_more && page.items.length;
        } while (more && valid());
      }
      socket.onopen=()=>{ if(valid()) socket.send(token); };
      socket.onmessage=({data})=>{
        pending=pending.then(async()=>{
          if(!valid()) return;
          const f=JSON.parse(data);
          if(f.kind==="ready") {
            const list=await conversations();
            for(const c of list.items) if(c.last_seq>(seq.get(c.conversation_id)||0)) await fill(c.conversation_id);
            const state=identity.role==="helper" ? null : await interaction();
            if(!valid()) return;
            emit({kind:"snapshot",items:list.items,state,replay:true});
            delay=350;onStatus("online");
          } else {
            if(f.kind==="message_created" && f.seq>(seq.get(f.conversation_id)||0)+1) await fill(f.conversation_id);
            emit(f);
          }
        }).catch(()=>socket.close());
      };
      socket.onclose=e=>{
        if(stopped || socket!==ws) return;
        if(e.code===1008) {onStatus("unauthorized"); stop(); return;}
        onStatus("reconnecting");
        retry=setTimeout(connect,delay);delay=Math.min(8000,delay*2);
      };
    }
    subscriptions.add(stop); connect(); return stop;
  }

  return {
    async exchange(code) {
      if (token) await this.logout();
      const {access_token,...me}=await call("session/exchange",{code},false,true);
      token=access_token;identity=me;return {...me};
    },
    async logout(){ try { if(token) await call("session/logout",{}); } finally {reset();} },
    me:()=>call("session/me"), interaction, conversations, messages, send, watchConversations,
    contacts:()=>call("contacts"),
    clear:(cid,through_seq)=>call(url(cid)+"/clear",{through_seq}),
    async uploadAudio(blob, duration_ms, client_upload_id) {
      const form=new FormData();
      form.append("file",blob,"voice");form.append("duration_ms",String(duration_ms));
      form.append("conversation_id","family");form.append("client_upload_id",client_upload_id);
      return call("media/audio",form);
    },
    audio:media=>call("media/"+esc(media)+"/content",undefined,true),
    startAssist:(id,body)=>call("alerts/"+esc(id)+"/assists",body),
    handoff:(aid,body)=>call("assists/"+esc(aid)+"/handoff",body),
    assistAction:(aid,body)=>call("assists/"+esc(aid)+"/actions",body),
    assist:aid=>call("assists/"+esc(aid)),
    archive:(cid,cursor=0)=>call(url(cid)+"/assists?cursor="+esc(cursor)),
    detail:id=>call("alerts/"+esc(id)+"/detail"),
    dashboard:()=>call("dashboard/elder_001"), history:()=>call("history/elder_001"),
    weekly:()=>call("weekly-report/elder_001"), childAction,
    confirmResolution:(id,outcome,expected_version,client_action_id)=>childAction(id,
      {action:"confirm_resolution",outcome,expected_version,client_action_id}),
    elderReply:(id,body)=>call("alerts/"+esc(id)+"/elder-reply",body),
    sendSOS:()=>call("events",{type:"sos_button",source:"web_sim",payload:{}}),
    turn:body=>call("assistant/turns",body)
  };
}
