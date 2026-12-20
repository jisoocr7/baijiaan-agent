# 百家安（BaiJiaAn）前/后/硬三端统一 API 契约 v1.0

> 用途：供 **韦昊（后端）**、**杨海英（前端）**、**谢政茹（硬件桥接）** 三城并行开发的唯一接口约定。
> 约定原则：前端可立即按本契约中的 JSON 示例用 Mock 先行开发；硬件端只需对接 **1 个接口（`POST /api/v1/events`）** 即可完全接入大脑。

---

[实时问安与三端联调](interactive.md) · [比赛联动与回执](competition.md) · [网页托管](hosting.md) · [演示客户端](../frontend/baijiaanApi.js)

## 一、基础约定

- **Base URL**：
  - 本地调试：`http://127.0.0.1:8000`
  - 三城联调 / 公网在线后端（阿里云杭州 ECS 24 小时常驻）：`http://47.110.151.209:8000`（接口文档：`http://47.110.151.209:8000/docs`）
- **编码与格式**：统一 `application/json; charset=utf-8`，比赛授权及通知时间使用 Unix 秒，其余日期时间参照各接口示例，如 ISO-8601（如 `2026-12-08T07:10:00+08:00`）。
- **公开接口** 服务信息、页面入口、发布状态、健康检查、场景目录、演示计数和 `/mcp` 工具无需会话。家庭数据响应禁止缓存。开发页面使用 localhost、127.0.0.1 或服务同源地址。
- **静默演示** 使用 `frontend/baijiaanApi.js` 自动生成临时会话。自建客户端以安全随机数生成 16 字节，编码成 32 位小写十六进制，通过 `X-BaiJiaAn-Demo` 请求头传递。`elder_001` 是当前演示会话的别名，响应返回独立的 `verify_` 标识。不要把会话值放入 URL、截图或日志。演示使用独立内存库，空闲两小时且无活动连接后在后续请求中清理，服务重启清空。普通演示不向飞书群发送消息。
- **比赛联动** 在 HTTPS 或本机回环上使用新配对值。操作员以空请求体调用 `POST /api/v1/demo/competition/activate` 或 `deactivate`，附加 `X-BaiJiaAn-Operator`。一次最多授权一个家庭，15 分钟自动失效，手动重置场景保留授权。启用和停用都返回 `silent`、`competition`。组别由服务端固定，客户端不能指定机器人地址。
- **通知回执** 通过 `GET /api/v1/demo/notifications?alert_id=…` 查询。省略编号返回本会话最新一条，尚无回执时 `notification` 为空。联动时订阅 WebSocket 的 `competition` 和 `notification` 消息。告警首帧优先发出，不能只看首帧的 `feishu_notified` 判定失败。详见[状态表](competition.md)。
- **家庭访问** 单户部署只允许服务端配置的 `BAIJIAAN_API_TOKEN` 通过 `X-BaiJiaAn-Token` 访问 `elder_001`，只能在 HTTPS 或安全隧道内使用。未配置时关闭家庭入口。请勿把家庭凭据放入前端或固件仓库。真实告警回复和回拨确认须携带具体告警 ID，紧急口述求救始终优先。演示场景和重置操作仅限演示会话。
- **兼容与异常** 旧版无凭据插座仅在未配置家庭凭据的 sim 模式接收 `ha.smart_plug` 的功率上报，单独隔离，不影响家庭状态。未鉴权返回 401，越权返回 403，失配告警别名返回 409，超过 64 KiB 返回 413，非法采样返回 422，限流返回 429。在线功率和能量须为有限非负数，开关量须为布尔值。过期、超前或乱序的普通采样返回 `ok=false`，不覆盖最新状态。

---

### 看板、周报或记忆返回 401 时

从 [baijiaanApi.js](../frontend/baijiaanApi.js) 导入方法，按实际目录调整路径。以下示例在同一个浏览器模块中复用一次演示会话。

```js
import { getDashboard, getWeeklyReport, listMemories } from "./baijiaanApi.js"

const [dashboard, weeklyReport, memories] = await Promise.all([
  getDashboard(), getWeeklyReport(), listMemories()
])
```

- 在开发者工具的 Network 面板检查请求是否包含 `X-BaiJiaAn-Demo`。只核对字段名，避免记录会话值。不要同时附加 `X-BaiJiaAn-Token`。
- 直接打开接口地址或自行调用 fetch 不会经过该模块。实时事件用 `connectEventsSocket`，不要把会话值放进 WebSocket 地址。
- 与插座桥接联调时，在首个请求和连接之前调用 `useDemoSession(key)`。桥接端的 `BAIJIAAN_DEMO_KEY` 必须与之匹配。确认使用同一会话后再比较读数。

[查看三项接口的公网对照结果](validation.md)

## 二、硬件事件和语音接入

[硬件联调入口](../hardware/联调必读.md) · [小智 S3 网关](../hardware/xiaozhi_s3/README.md)

C3 自动生成独立演示值或使用手动配对值，演示请求带 X-BaiJiaAn-Demo。雷达断流上报 online=false、state=unavailable。S3 网关同时使用 WS 接收问候、elder-reply 回复及 events 主动求助。

### 晨间工作流状态

`morning_check` 使用服务端时间、个人基线和最近上报。无新鲜功率证据时返回设备检查提示。真实告警按 `WAITING_ELDER_REPLY → WAITING_PHONE_CONFIRM → WAITING_CHILD_CONFIRM → ESCALATED_TO_COMMUNITY` 推进。`deadline` 为 Unix 秒，未计时为 null。`simulated` 标识预设演示。明确求救直接返回 L4 的 `EMERGENCY_TRIGGERED`。通知成功看 `feishu_notified`。Trace 的 `workflow_status` 记录该次状态转换，`tool_calls` 仅记录模型主动发起的工具调用，不含系统预取。晨间研判的首轮模型请求显式指定 `check_sensor_health`，工具执行后进入无工具的结论轮。若缺少工具请求或模型超时，保留确定性守护流程。

### 1. 上报设备或传感事件：`POST /api/v1/events`

无论是 **Home Assistant 转发的真米家插座/门磁/雷达事件**，还是 **网页端评委点击的模拟事件**，全部统一走此接口！

**请求示例（米家智能插座通电 / 门磁打开 / 雷达心跳 / 模拟 CO 报警）：**
```json
{
  "user_id": "elder_001",
  "source": "ha.smart_plug",
  "type": "power",
  "payload": {
    "device_id": "kettle_plug_01",
    "device_name": "厨房电水壶插座",
    "power_w": 1520.5,
    "state": "on",
    "is_real_hardware": true
  },
  "confidence": 0.98,
  "sensitivity": "low"
}
```

**约定的标准 `source` / `type` 枚举：**
| 场景 | `source` | `type` | 关键 `payload` 字段 |
|---|---|---|---|
| 智能插座用电 | `ha.smart_plug` | `power` | `power_w`, `state` (`on`/`off`/`offline`), `online` (`true`/`false`), `device_name`（`>=5W` 识别为通电活动并自动撤警；`online:false` / `state:"offline"` 识别为 `device_fault` 离线维保，不误报老人异常） |
| 门窗传感器 | `ha.door_sensor` | `door_open` | `is_open` (`true`/`false`), `location` (`大门`/`卫生间`) |
| 毫米波存在感应 | `ha.mmwave_radar` | `presence` | `occupied` (`true`/`false`), `still_minutes`, `energy`（用于定期自检） |
| 实体按键求助 | `ha.safety_alarm` | `sos_button` | 红键短按或运行中按 BOOT。演示长按红键满 2 秒发送 co_alarm，is_real_hardware=false |
| 小智独立求助 | `xiaozhi_voice` | `voice_sos` | 直接发送事件。普通问安通过下方 elder-reply 提交 reply_text，channel 使用 xiaozhi_voice |
| 危险报警（绕过大模型） | `ha.safety_alarm` | `co_alarm` / `gas_alarm` / `smoke_alarm` | `level` (`critical`), `room` |
| 钱袋子风险信号 | `mobile.guard` | `scam_risk` | `call_risk`, `opened_bank_app`, `amount`, `merchant_category` |

**响应示例：**
```json
{
  "ok": true,
  "event_id": "evt_20261208_001",
  "route": "rule_fast_path | urgent_bypass_llm | openjiuwen_agent",
  "summary": "检测到厨房电水壶通电（1520.5W），符合 06:50 晨间烧水基线，已记入今日活动。",
  "active_alert": null
}
```

---

## 三、前端演示台与子女端接口（杨海英主用）

### 2. 获取首页全量快照：`GET /api/v1/dashboard/{user_id}`
用于渲染“王奶奶的家”设备状态、最近时间线、当前告警卡片与设备自检健康度。

**响应示例：**
```json
{
  "elder": {
    "user_id": "elder_001",
    "name": "王奶奶",
    "age": 72,
    "dialect": "河南话",
    "living_mode": "alone",
    "baseline_summary": "平时 06:50 烧水，07:30 开大门，21:40 关电视"
  },
  "devices": [
    {
      "device_id": "kettle_plug_01",
      "name": "电水壶智能插座",
      "type": "smart_plug",
      "online": true,
      "self_check_ok": true,
      "last_value": "0.0W（今日未通电）",
      "last_seen": "2026-12-08T07:10:00+08:00",
      "is_real_hardware": true
    },
    {
      "device_id": "front_door_01",
      "name": "入户门磁",
      "type": "door_sensor",
      "online": true,
      "self_check_ok": true,
      "last_value": "关闭",
      "last_seen": "2026-12-08T07:10:00+08:00",
      "is_real_hardware": true
    }
  ],
  "active_alert": {
    "alert_id": "alt_0710_01",
    "level": 3,
    "title": "妈妈今早还未检测到晨间活动",
    "status": "WAITING_CHILD_CONFIRM",
    "timeline": [
      { "time": "21:40", "text": "昨晚电视关闭，进入夜间休息" },
      { "time": "06:50", "text": "平时起床烧水" },
      { "time": "07:10", "text": "晨间活动未出现，音箱主动问候未回应" },
      { "time": "07:15", "text": "百家安自动拨打老人手机，仍未接听" },
      { "time": "07:18", "text": "已向您发送提醒，请尽快回拨确认" }
    ]
  },
  "agent_traces": [
    {
      "ts": "07:10:01",
      "stage": "事件中枢 · 规则预筛",
      "detail": "多源信号全静默，转交 openJiuwen 平安研判 Agent"
    },
    {
      "ts": "07:10:02",
      "stage": "openJiuwen Workflow · 分级守护",
      "detail": "启动四级守护工作流，执行第 1 级：语音终端方言问候"
    }
  ]
}
```

### 3. 评委一键触发预设演示场景：`POST /api/v1/scenarios/{scenario_id}/trigger`
- 可先调用 **`GET /api/v1/scenarios`** 获取全部预设演示场景的中文标题、徽章与简介，供前端自动渲染体验按钮。
- **内置 7 个 `scenario_id`（全部真实驱动后端事件中枢与 openJiuwen 多智能体，非假 Mock）：**
  1. `morning_anomaly_no_reply`：07:10 晨间未烧水 + 问候未回应 → 快进至 L3 等待家属确认
  2. `morning_anomaly_elder_ok`：07:10 晨间未烧水 → 音箱问候 → 老人回应“我起晚了，好着呢” → 解除演示告警
  3. `co_emergency_bypass`：一氧化碳/燃气报警 → **绕过大模型秒级直达**，音箱+电视播报自救指引并同步通知子女/邻居
  4. `scam_transfer_warning`：可疑来电 + 异常大额转账风险 → 钱袋子 Agent 中立第三方体面劝说 + 子女知情
  5. `prompt_injection_defense`：恶意短信提示注入攻击（试图关闭报警）→ **`openJiuwen` 安全护栏强制拦截**
  6. `daily_greeting_report`：根据授权生成问安摘要，提醒子女打电话
  7. `mmwave_self_check_fault`：毫米波连续 3 次能量值僵死 → 触发“**在线 ≠ 在工作**”设备自检故障提醒（不误报老人异常）

- **补充实用接口**：
  - `GET /`：服务欢迎页与全量核心接口入口索引；
  - `GET /api/v1/weekly-report/{user_id}`：默认仅返回问安简报，关闭 AI 问安则不生成简报。健康记忆仅在明确关闭仅分享摘要后返回；
  - `POST /api/v1/demo/reset?user_id=elder_001`：一键重置当前演示告警与设备瞬态（保留长期记忆，方便评委与拍视频反复重演）；
  - `GET /api/v1/metrics`：查看规则快路径/紧急直达/openJiuwen 路由占比、省 token 比例及公网防刷限流余量。

### 4. 老人语音/电视快捷回应：`POST /api/v1/alerts/{alert_id}/elder-reply`
```json
{ "reply_text": "我今天起晚了，好着呢", "channel": "web_sim" }
```

channel 可选 `web_sim`、`xiaozhi_voice`、`tv_remote`。求助无需等待问安，可直接调用 `sendSOS()`。

### 5. 子女端接手、回拨、协助与结案：`POST /api/v1/alerts/{alert_id}/child-action`
```json
{ "action": "take_over" }
```

保留 callback_confirmed_safe、request_neighbor_visit、dismiss。新增动作、结案结果和历史见[处置流程](interactive.md)。

### 6. 长期记忆查看与隐私一键删除（呼应隐私合规卖点）
- `GET /api/v1/memory/{user_id}`：返回作息基线、称呼方言画像、情景记忆条目列表（每条含 `mem_id`、`category`、`content`、`updated_at`）。
- `DELETE /api/v1/memory/{user_id}/{mem_id}`：删除单条记忆（如老人说“把这个忘了”）。
- `PATCH /api/v1/consent/{user_id}`：开关“基础守护 / 钱袋子守护 / AI 问安”分模块授权。

### 7. 实时推送流：`WS /ws/events/{user_id}`
浏览器端以 `bja.demo.v1` 子协议建立连接，5 秒内发送演示会话值作为首个文本帧。命令行客户端使用与 HTTP 相同的请求头。授权通过后才返回快照。紧急告警帧优先发送，外部通知结果以事件接口响应为准。

后端每发生一次硬件事件、规则预筛、openJiuwen Agent 思考步骤、语音播报指令或告警升级，实时推送 JSON 帧到前端大屏（含 `voice_tts_text` 字段供前端浏览器直接朗读）。
