# 百家安 · 前端与飞书联调

**评委体验默认静默。** 需要展示真实通知时，由操作员临时授权一个手动配对的演示家庭。只有后端连接指定的飞书测试群。网页、ESP32 和插座都不保存机器人地址。

## 1. 哪些动作会推送

| 操作 | 普通演示、离线预览 | 已授权的比赛联动 |
| --- | --- | --- |
| 开始问安、正常回应平安 | 不发 | 不发 |
| 问安多次未回应 | 不发 | 到 L3 时发风险提醒，升至 L4 时发升级通知 |
| 老人 SOS、问安中求助、环境紧急告警 | 不发 | 发紧急提醒 |
| 反诈风险、请求邻居上门 | 不发 | 分别发风险提醒、协助请求 |
| 家属接手、已告警事件结案 | 不发 | 分别发接手通知、处理结果 |

在线调用 `triggerScenario()` 时，按实际产生的事件判断。下表列出七个预设场景在已授权、未限流时的首次通知。前端始终以通知回执为准。

| 场景 | 场景 ID | 首次通知 |
| --- | --- | --- |
| 晨间未回应 | `morning_anomaly_no_reply` | `alert` |
| 本人及时报平安 | `morning_anomaly_elder_ok` | 无 |
| 一氧化碳告警 | `co_emergency_bypass` | `emergency` |
| 反诈转账提醒 | `scam_transfer_warning` | `alert` |
| 恶意短信防护 | `prompt_injection_defense` | `alert` |
| 毫米波自检故障 | `mmwave_self_check_fault` | 无 |
| 日常问候与简报 | `daily_greeting_report` | 无 |

## 2. 怎样保留静默演示并临时授权

使用 [baijiaanApi.js](../frontend/baijiaanApi.js)。普通页面保留现有的 `silent === true` 校验。比赛入口单独提供给操作员，清楚标出目标测试群和授权到期时间。页面打开、刷新或切换场景时都不要自动激活。

```js
import * as api from "./baijiaanApi.js";

// 普通演示页面。各页在同一浏览器、同一站点打开。
const room = await api.joinDemoSession();
if (room.silent !== true) throw new Error("请退出联动，重新进入静默演示");
renderDashboard(room.snapshot);
```

比赛联动时，先停止旧的订阅和轮询，在每个页面手动配对。以下示例中的 `renderDashboard` 等渲染函数由页面提供。操作员凭据只在本人明确确认后从密码输入框读取，用完立即清空。

```js
async function pair(input) {
  const key = input.value.trim();
  input.value = "";
  const room = await api.pairDemoSession(key);
  renderDashboard(room.snapshot);
  renderMode(room.silent, room.competition);
}

async function switchCompetition(enable, passwordInput) {
  const operator = passwordInput.value;
  passwordInput.value = "";
  const change = enable ? api.activateCompetition : api.deactivateCompetition;
  await change(operator);
  const room = await api.getDemoSession();
  renderMode(room.silent, room.competition);
}
```

- `pairDemoSession(key)` 依次调用 `useDemoSession(key)` 和 `POST /api/v1/demo/session`。手动配对只保存在页面内存，刷新后需重新配对。配对后调用 `joinDemoSession()` 也会沿用手动配对值。
- 手动配对后仅允许访问同一协议、主机和端口。若显式传入 `baseUrl`，后续 API 和 `watchDemo` 均使用同一地址，避免将配对凭据误发给其他站点。
- `competition.configured` 表示服务端配置是否就绪，`competition.enabled` 表示当前家庭已授权。显示 `group_label`、`expires_at`，以服务端返回值为准。未配置、请求失败或状态不明时，禁用联动操作并提示重新查询。
- 每次授权 15 分钟，一次一个家庭。仅 HTTPS 或本机回环允许操作和接入联动家庭。公网 HTTP 只用于静默演示。**用公网明文连接过的家庭不能直接升级为联动家庭**，请在受保护的连接上用全新配对值重新配对。操作员凭据不经 URL、日志、群聊、网页源码或浏览器存储传递。
- 结束时先调用 `deactivateCompetition(operator)`，再查 `getDemoSession()` 确认静默，随后停止订阅、各页调用 `leaveDemoSession()`。重置场景、关闭页面和退出本地配对均不会撤销服务端授权。

服务端需要独立测试群机器人配置 `BAIJIAAN_COMPETITION_WEBHOOK` 和随机操作员凭据 `BAIJIAAN_COMPETITION_OPERATOR`（32–256 位可见 ASCII 字符，不含空格）。这两项都不能复用家庭凭据。不要把环境变量值打包到网页中。

| 接口 | 返回 |
| --- | --- |
| `POST /api/v1/demo/session` | `session_id`、`snapshot`、`silent`、`competition`、`notification` |
| `POST /api/v1/demo/competition/activate` 或 `POST /api/v1/demo/competition/deactivate` | 发送空请求体，返回 `silent`、`competition` |
| `GET /api/v1/demo/notifications?alert_id=…` | `silent`、`competition`、`notification` |

所有接口都由客户端附加 `X-BaiJiaAn-Demo`。仅启用和停用时增加 `X-BaiJiaAn-Operator`。403 时核对传输方式和授权，409 时检查是否已绑定另一家庭、仍有进行中的事件或使用过明文会话，503 时检查后端测试群配置。不要自动重试授权。

## 3. 网页、ESP32、插座如何配对

三端使用同一个后端和同一个随机临时配对值（16 字节随机数编码成 32 位小写十六进制）。该值与操作员凭据分开。只在本地配置，不写入 URL、截图、群聊或 Git。不要用响应中的 `session_id` 代替配对值。

| 端 | 设置 |
| --- | --- |
| 老人端、子女端、控制台 | 每个页面调用 `pairDemoSession(key)`，核对返回的 `session_id` 一致 |
| ESP32-C3 | 在本地固件配置 `DEMO_KEY`，家庭令牌留空。公网联动还需设置 HTTPS 的 `EVENTS_URL` 和 `ROOT_CA`，详见[固件说明](../hardware/esp32_c3_sensor_hub/README.md) |
| 插座桥接 | 运行时设置 `BAIJIAAN_DEMO_KEY`，不设置家庭令牌。使用实际桥接上报，自检模式不代表真机已联动 |

设备必须支持并正确验证目标 HTTPS 服务，才能通过公网接入已授权家庭。仅支持 HTTP 的固件继续使用独立静默家庭，不要把联动配对值发往明文端点。设备上报成功仅说明后端收到数据，是否触发通知取决于事件类型。

## 4. 如何展示通知状态

```js
const stop = api.watchDemo(frame => {
  if (!["notification", "competition"].includes(frame.kind)) renderEvent(frame);
}, {
  onCompetition: (silent, competition) => renderMode(silent, competition),
  onNotification: receipt => renderReceipt(receipt)
});

async function refreshNotification(alertId) {
  const state = await api.getDemoNotifications(alertId);
  renderMode(state.silent, state.competition);
  renderReceipt(state.notification);
}
```

WebSocket 的 `{kind: "competition", silent, competition}` 帧通过 `onCompetition` 同步启用、停用和到期状态。`kind: "notification"` 帧通过 `onNotification` 交付 `frame.notification`。页面重连、切换案件、启停授权后调用 `refreshNotification(alertId)`。不传编号时查询本家庭最新一条。离开页面前执行 `stop()`。

| 回执 | 页面建议 |
| --- | --- |
| `notification === null` | 无通知记录。若 `silent` 为真，显示“静默演示” |
| `status === "pending"` | 发送中 |
| `status === "sent"` | 飞书机器人已接受。用 `new Date(sent_at * 1000)` 展示发送时间，不代表家属已读 |
| `status === "failed"` | 发送失败或未获确认，按 `reason` 提示，例如超时、机器人拒绝 |
| `status === "suppressed"` | 未发送，按 `reason` 提示限流或未配置 |

按 `alert_id` 和 `kind` 区分每次通知。收到 `feishu_notified: false` 时先检查 `status`，避免把静默或发送中误显示为失败。不要因通知失败重新触发 SOS 或重复提交处置。

同一家庭、同一案件、同一通知类型去重。测试群在最近 60 秒内最多尝试发送 12 次，达到 8 次后仅接收紧急告警。静默、授权已失效、超过限额分别对应 `silent`、`inactive`、`rate_limited`。清空场景不会重置群限额。

## 5. 接手与结案

接手调用 `sendChildAction(alertId, "take_over")`，结案调用 `confirmResolution(alertId, outcome)`。操作成功与飞书发送成功分别显示。通知类型包括 `emergency`、`alert`、`escalation`、`neighbor_request`、`take_over`、`resolution`。区分核实平安、已处置、专业移交、手动结束，手动结束不代表已确认安全。

## 6. 发布与验证

提交可联调的静态构建目录，入口为 `index.html`，资源使用相对路径或 `/demo/` 前缀，包含新版客户端。服务端通过 `GET /api/v1/frontend/status` 返回发布状态。仅 `ready: true` 表示已经挂载构建。离线预览 HTML 不能验证接口、飞书或真机。

页面挂载在 `/demo/`。客户端在该路径或 HTTPS 页面默认请求同源 API，WebSocket 跟随使用 WS 或 WSS。域名、证书与 HTTPS 入口需独立配置，部署静态文件不会自动获得 HTTPS 地址。详见[发布与接入说明](hosting.md)。

在仓库根目录用 Node.js 22 或更新版本运行。第一条使用本地模拟请求，第二条仅创建临时演示会话和读取状态。两条均不向群发消息。

```sh
node scripts/verify_competition.mjs --self-test
node scripts/verify_competition.mjs http://127.0.0.1:8000
```
