# 小安实时问安与三端联调

[返回首页](../README.md) · [客户端](../frontend/baijiaanApi.js) · [接口契约](api_contract_v1.md) · [Swagger](http://47.110.151.209:8000/docs)

七个快捷场景可直接展示结果。需要老人现场回答时，请使用实时问安。演示只处理合成数据。三端共用同一个演示家庭，默认静默。需要展示通知时，按[比赛联动说明](competition.md)单独配对、授权和查询回执。

## 第一次接入

在同一个浏览器、同一前端来源（协议、主机、端口一致）的三个标签页中加载新版模块。先打开老人端和子女端，再打开控制台。以下代码放在各页面入口，按页面设置 role。

```js
import * as api from "./baijiaanApi.js";

const role = "elder"; // elder、family 或 console
const room = await api.joinDemoSession();
if (!room.silent) throw new Error("请检查演示配置");
const stop = api.watchDemo((frame, view) => {
  // 这里更新页面状态。reset 时清除旧告警和倒计时。
  console.log(frame.kind, view?.interaction_state, view?.alert_level);
}, {
  onVoice: role === "elder" ? text => {
    const voice = new SpeechSynthesisUtterance(text);
    voice.lang = "zh-CN";
    speechSynthesis.cancel();
    speechSynthesis.speak(voice);
  } : undefined,
  onStatus: status => console.log(status)
});
window.addEventListener("pagehide", stop, {once:true});
```

- 默认各页独立。调用 `joinDemoSession()` 才会在本机共享。浏览器共享记录有效期 2 小时，服务端空闲回收时间为 2 小时。跨设备可在各端调用 `useDemoSession(key)` 代替自动加入，使用同一随机生成的 32 位小写十六进制演示值。响应中的 session_id 仅用于核对。凭据不要写进 URL、截图或仓库。
- 演示前让老人端完成声音启用和麦克风授权。前端负责语音识别和播报，后端接收识别完成的文字。公网当前为 HTTP，建议从 localhost 开发页测试麦克风，保留字幕、文本输入和独立求助按钮。语音识别未就绪时不要提交空话或把超时当作平安。
- 只在老人端绑定一次 onVoice。客户端按 utterance_id 去重，重连快照只恢复状态。退出时先停止各页订阅，需要清空演示时执行 `await api.resetDemo()`，最后执行 `api.leaveDemoSession()` 并关闭旧页面。

## 从问安到处置

| 操作 | 接口或客户端方法 | 页面行为 |
|---|---|---|
| 三端加入 | POST `/api/v1/demo/session` | 用返回的 snapshot 和连接后首帧初始化 |
| 控制台开始 | POST `/api/v1/demo/interactive/start`，即 `await api.startInteractive()` | 停在 L1。按 active_alert.deadline（Unix 秒）倒计时。已有未结告警时返回 409，先恢复当前状态 |
| 老人回答 | `await api.sendElderReply(alertId, text)` | 用提问时的 alert_id。明确平安后撤销普通问安，含糊回答保留期限，求助优先。不要把过期回复重发给新告警 |
| 随时求助 | `await api.sendSOS()` | 走事件接口，无须先发起问安。立即进入 L4，绕过大模型 |
| 子女接手 | `await api.sendChildAction(alertId, "take_over")` | 根据返回的 ok、alert、message 更新页面。接手和到场均不代表已经平安 |
| 查看处置 | GET `/api/v1/history/{user_id}`，即 `await api.getCaseHistory()` | 近 7 天最多 100 条。周报的 cases 同步返回 records、pending、completed、superseded。被新事件取代的记录单列 |

默认加速下 L1、L2、L3 分别等待 30、15、45 秒。调用 `startInteractive(false)` 使用 5、3、15 分钟。前端只展示剩余时间，升级由服务器执行。

小安读取 interaction 的 interaction_state、awaiting_reply、alert_level、alert_id、voice_tts_text 和 utterance_id。idle 待机，thinking 处理中，greeting 播报，listening 等待回答，safe 已核实平安，concerned 待跟进，emergency 紧急。搭配文字提示，避免只用爱心颜色传达状态。

## 子女端操作

在 child-action 中传 action。回拨未接用 callback_no_answer。请求邻居用 request_neighbor_visit，接单用 neighbor_accepted，到场用 neighbor_arrived。无法协助用 neighbor_unavailable，再用 request_backup 改请备用联系人。发现危险立即 report_emergency。界面只记录处置进展，不能据此宣称已实际拨号或完成线下救援。

核实后调用 `await api.confirmResolution(alertId, "professional")`。outcome 可选 professional（专业接手）、handled（已核实处理完成）、safe（确认平安）。紧急和反诈事件不接受 safe 直接结案。

## 控制台证据

- 用 `await api.getDemoTrace(alertId)` 读取 GET `/api/v1/demo/trace/{alert_id}`。只展示 steps 中已有的来源、阶段、耗时和工具名。internal_tool 是进程内调用。点击查验按钮执行 `await api.inspectMcp(alertId)` 后再刷新轨迹，成功请求才显示 mcp。不同会话不可互查。
- 看板 devices 按 source_kind 区分 sample、simulated、hardware。显示 power_w、sample_ts、last_event 和 liveness。空功率显示“暂无读数”。在线与数据新鲜度分别显示，过期、离线或故障不能推断老人失联。演示家庭不读取真实家庭数据，CO 场景为模拟。
- 复验使用 Node 22 运行 `node scripts/verify_interactive.mjs http://127.0.0.1:8000`。已配置模型时追加 `--live` 核对内部工具调用。此脚本验证接口和三路订阅，不验证真人语音或实物设备。
