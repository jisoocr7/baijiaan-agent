# 系统架构设计

> **参赛作品**：《百家安 —— 做老百姓的 Agent》（首届 openJiuwen 智能体创新大赛 · 设备互联赛道）  
> **参赛团队**：百事可安队（韦昊、杨海英、谢政茹）  
> **运行底座**：`openjiuwen==0.1.21` + FastAPI + SQLite + 跨品牌异构边缘硬件（阿里云公网常驻 `http://47.110.151.209:8000`）

---

## 1. 设计目标

针对中国独居/空巢老人居家安全痛点，现有智能家居与监控方案存在四大核心短板：**摄像头侵犯尊严与隐私、死板规则导致严重误报疲劳、品牌网关绑定抬高部署门槛、以及大模型直连传感器带来的高延迟与高 Token 成本**。

《百家安》的架构设计遵循四项确定性工程原则：
1. **无摄像头、低成本、协议中立**：仅用 1 只 3C 强电成品 Wi-Fi 智能插座 + 百元级开源免焊 ESP32 节点（ESP32-C3 雷达/门磁/SOS 传感盒 + 开源小智 ESP32-S3 语音盒），基础全套物料成本约 ¥170–225，彻底摆脱高溢价专有网关。
2. **倒金字塔三层确定性路由**：生命安全告警（CO/燃气/烟雾/SOS）`规则判定目标 < 5 ms`、**0 LLM Token** 硬直达；常规传感心跳按事件驱动走规则快路径（真机历史无需模型事件占比 99.7%）；仅将模糊语境、方言关怀与反诈情景研判交给 `openJiuwen` 多智能体。
3. **Coyote Time（宽容缓冲窗）与尊严守护**：非致命异常坚持“先温和问老人本人 → 给足缓冲回应时间 → 无回应再按 L1→L4 逐级升级”，平安回复撤警并记录反馈，绝不直接惊扰子女或冻结老人账户。
4. **Liveness（活性自检）与优雅降级（Graceful Degradation）**：严格区分“设备离线/读数冻结（`device_fault`）”与“老人失联”，大模型异常时降级至确定性本地兜底播报。

---

### 会话与通知边界

家庭通道和演示通道分别使用独立事件中枢。家庭通道按授权访问持久化记录，演示通道把临时会话映射到独立用户，数据保存在内存中。架构图中的飞书推送属于家庭通道。模拟告警仍可通过 HTTP 和 WebSocket 查看，无法触发外部群通知。参见[访问校验](../src/baijiaan/api/access.py)和[隔离验证](validation.md)。

## 2. 总体架构

### 2.1 架构图

```mermaid
flowchart TB
    subgraph Edge["1. 物理边缘感知与执行层（协议中立 · 异构解耦）"]
        P1["米家智能插座 3 (3C 强电成品)<br/>Wi-Fi → Home Assistant → plug_bridge.py"]
        P2["自制 ESP32-C3 采集盒 (无网关免焊 DIY)<br/>HLK-LD2410C 雷达 + MC-38 门磁 + 红色 SOS 键"]
        P3["自制开源小智 ESP32-S3 语音终端<br/>方言播报 / 语音回复 / 遇险呼救"]
    end

    subgraph Hub["2. 确定性事件中枢（BaiJiaAnEventHub · 三层前置路由）"]
        API["FastAPI 统一入口<br/>POST /api/v1/events · 限流与配额护栏"]
        T0["Tier-0 生命安全直达层<br/>规则判定目标 < 5 ms · 0 Token · 绕过大模型"]
        T1["Tier-1 规则快路径与 Liveness 活性自检<br/>低功率 >=5W 识别 · 离线/卡死分流 device_fault"]
        T2["Tier-2 复杂异常分派口"]
    end

    subgraph Brain["3. openJiuwen 0.1.21 多智能体与记忆层"]
        WF["openJiuwen Workflow (baijiaan_morning_guard)<br/>Start → EvidenceGate → Confirm → Dispatch → End"]
        PG["PromptInjectionGuard 安全护栏<br/>中英文越狱与诱导转账拦截"]
        AG["openJiuwen ReActAgent 协作集群<br/>SafetyAnalyst / EmpathySpeaker / ReplyClassifier / MoneyGuard / Companion"]
        MEM[("SQLite 长期记忆库<br/>画像 / 作息基线 / 情景反馈 / 脱敏拦截 / 权限开关")]
    end

    subgraph Client["4. 多端适老化交互与通知层（Progressive Disclosure）"]
        WEB["双模式 Web 控制台（用户版 / 功能演示）<br/>实时状态 · 7 场景触发 · 折叠 AgentTrace"]
        FS["飞书 3 人群交互卡片机器人<br/>橙色分级提醒 / 红色紧急直达"]
        TV["语音 / 电视大屏播报<br/>方言温和问候与自救指引"]
    end

    P1 -->|HTTP JSON| API
    P2 -->|HTTP JSON 直连云端| API
    P3 -->|语音应答 / MCP| API

    API --> T0
    API --> T1
    T1 -->|模糊异常 / 静默超时 / 反诈| T2

    T0 --> FS
    T0 --> TV
    T1 -->|常规心跳更新基线 / 设备报修| MEM
    T1 --> WEB

    T2 --> PG
    PG --> WF
    PG --> AG
    WF <--> MEM
    AG <--> MEM
    WF --> FS
    AG --> TV
    WF --> WEB
    AG --> WEB
```

### 2.2 分层说明

| 层级 | 核心模块与代码位置 | 职责说明 |
|---|---|---|
| **物理边缘感知层** | `hardware/xiaomi_plug_bridge/plug_bridge.py`、`hardware/esp32_c3_sensor_hub/baijiaan_esp32_c3.ino`、`src/baijiaan/adapters/edge_bridge.py` | 抹平不同品牌与协议差异，将米家插座实时功率/离线态、ESP32-C3 雷达能量值/门磁开关/SOS 按键统一封装为标准 `StandardEvent` JSON 上报云端。 |
| **确定性事件中枢层** | `src/baijiaan/hub/event_hub.py`、`src/baijiaan/api/rate_limit.py` | 承担统一事件接纳、公网防刷限流、Tier-0 高危硬直达、Tier-1 规则预筛与设备活性自检（区分 `unavailable`/读数冻结与正常待机），大幅压缩无效 LLM 调用。 |
| **openJiuwen 智能体与记忆层** | `src/baijiaan/agents/escalation_workflow.py`、`src/baijiaan/agents/guardian_agents.py`、`src/baijiaan/memory/store.py` | 基于 `openjiuwen==0.1.21` 编排确定性 L1→L4 守护工作流与 5 个职责解耦的 `ReActAgent`，结合 SQLite 个人基线记忆与 `PromptInjectionGuard` 安全护栏输出温和、可审计的决策轨迹。 |
| **多端适老化交互层** | `src/baijiaan/api/app.py`、`src/baijiaan/adapters/feishu.py`、`frontend/baijiaanApi.js` | 提供 REST + WebSocket 双通道、飞书 Webhook 交互卡片、浏览器语音播报文本（`voice_tts_text`）及渐进披露式前端接口。 |

---

## 3. 多 Agent 协作流程

### 3.1 Agent 分工

系统在 `openJiuwen` 之上将“确定性流程控制”与“语境理解/温和表达”彻底解耦，包含 **1 条核心确定性 Workflow** 与 **5 个专职 `ReActAgent`**（均封装于 `BaiJiaAnAgentBrain`）：

| 组件 / Agent 标识 | 类型与模型策略 | 核心职责 | 所在代码位置 |
|---|---|---|---|
| **`baijiaan_morning_guard`** | `openJiuwen Workflow`（`Start → EvidenceGate → Confirm → Dispatch → End`） | 确定性编排晨间异常核验、先问本人、遇险直跳与 L1→L4 逐级升级状态机，杜绝大模型跳步或漏通知。 | `src/baijiaan/agents/escalation_workflow.py` |
| **`baijiaan_safety_analyst`** (`safety_analyst_agent`) | `openJiuwen ReActAgent`（推理模型 `qwen-plus`） | 结合个人作息基线、长期记忆与多源静默信号，输出结构化风险等级与是否启动音箱问候的建议。 | `src/baijiaan/agents/guardian_agents.py` |
| **`baijiaan_empathy_speaker`** (`empathy_speaker_agent`) | `openJiuwen ReActAgent`（轻量快速模型） | 将系统告警转写为带方言温度（如河南话）、绝不说教、不提“监控/异常”的 35 字内语音问候。 | `src/baijiaan/agents/guardian_agents.py` |
| **`baijiaan_reply_classifier`** (`elder_reply_classifier_agent`) | `openJiuwen ReActAgent` + `PromptInjectionGuard` | 解析老人自然语言回复，结构化提取 `is_safe`、`health_note`（身体不适信号）与 `baseline_note`（作息微调）。 | `src/baijiaan/agents/guardian_agents.py` |
| **`baijiaan_money_guard`** (`money_guard_agent`) | `openJiuwen ReActAgent` + `PromptInjectionGuard` | 识别陌生高危来电 + 大额支付组合风险，以中立第三方口吻降温劝阻（引用权威提示，永不冻结老人账户）。 | `src/baijiaan/agents/guardian_agents.py` |
| **`baijiaan_companion`** (`companion_greeting_agent`) | `openJiuwen ReActAgent`（推理模型 `qwen-plus`） | 聚合本周作息与健康对话记忆，生成《本周平安简报》并温和提醒在外子女抽空亲自致电。 | `src/baijiaan/agents/guardian_agents.py` |

**典型异常协作时序（晨间未烧水 + 先问后升）：**

```mermaid
sequenceDiagram
    participant Dev as 边缘硬件 (插座/门磁/雷达)
    participant Hub as BaiJiaAnEventHub
    participant WF as openJiuwen Workflow
    participant AG as openJiuwen ReActAgents
    participant Mem as SQLite 记忆库
    participant Family as 老人音箱 / 飞书3人群 / Web

    Dev->>Hub: POST /api/v1/events (日常心跳)
    Hub-->>Dev: Tier-1 设备状态更新
    Hub->>Mem: 读取家庭基线、活动历史及授权
    Hub->>WF: 提交晨间检查 Observation
    WF-->>Hub: 返回分级 Decision
    alt 需要本人确认
        Hub->>AG: 查询只读工具，研判后生成问候
        Hub->>Family: L1 问候
        Family->>Hub: 本人回应或等待到期
        Hub->>WF: 提交回复分类或超时事件
        WF-->>Hub: 撤警或推进一级
        Hub->>Mem: 持久化状态及截止时间
    else 明确求救
        Hub->>Family: 紧急规则直接触发 L4
    end
```

---

## 4. 上下文与记忆

长期记忆模块由 `src/baijiaan/memory/store.py`（`BaiJiaAnMemoryStore`）基于本地轻量 SQLite 实现，做到**按 `user_id` 严格隔离、敏感信息写入前硬脱敏、每条记忆对用户透明且可一键删除**：

- **三张核心数据表**：
  1. `elder_profiles`：存储老人称呼偏好、方言、居住模式、常驻烧水时间基线（如 `06:50`）与紧急联系人映射；
  2. `memories`：按 `profile`（称呼与沟通偏好）、`baseline`（作息与消费基线）、`health`（对话中捕捉的膝盖疼/没睡好等弱健康信号）、`feedback`（误报撤警反馈）四类沉淀情景记忆；
  3. `consents`：分模块授权开关（`basic_guard`、`money_guard`、`ai_greeting`、`child_share_summary_only`）。
- **硬性隐私防线**：所有文本落库前强制经过 `scrub_forbidden_fields()` 正则脱敏，自动抹除 16–19 位银行卡号与验证码/密码；同时暴露 `GET/DELETE /api/v1/memory/{user_id}` 支持老人随时说“把这个忘了”删除单条记忆。
- **会话与恢复**　每次状态转换创建独立 Workflow Session。SQLite 的 `guard_state` 保存待处理告警与截止时间，`morning_activity` 保存有效晨间活动，`guard_check_day` 控制每日自动检查。

---

## 5. 多模态设计

《百家安》坚持**“无摄像头多信号融合 + 适老化多通道输出”**：
- **多源感知输入模态**：
  - **电力遥测模态**：米家智能插座 3 实时功率（W）与离线态（`unavailable`），区分 `>=50W` 烧水、`5–50W` 低功率家电运行、`0W` 待机与设备离线；
  - **射频与开关物理模态**：`HLK-LD2410C` 24GHz 毫米波人体存在能量值（支持连续 3 帧冻结自检）、`MC-38` 门磁开关量、红色物理紧急求助键；
  - **自然语言与风控模态**：老人语音回复文本、陌生来电与大额支付风险上下文。
- **多通道适老化输出模态**：
  - **老人侧（极简零学习成本）**：方言自然语音播报（`voice_tts_text`，支持开源小智 S3 与浏览器 TTS 双兜底）+ 电视大字弹窗指引；
  - **子女侧（Progressive Disclosure 渐进披露）**：飞书群交互式卡片（橙色常规分级提醒 / 红色紧急直达，仅展示脱敏平安摘要与时间线）+ Web 双模式控制台（默认只看平安摘要，点击展开底层 `AgentTrace` 与省 Token 指标）。

---

## 6. 接口设计

前、后、硬三端统一对接阿里云公网后端（`http://47.110.151.209:8000`，限同源或本地开发来源），完整 JSON Schema 见 [`docs/api_contract_v1.md`](api_contract_v1.md)，在线交互文档见 `http://47.110.151.209:8000/docs`：

| 端侧 | 核心接口 | 作用 |
|---|---|---|
| **硬件统一入口** | `POST /api/v1/events` | 接收米家插座、ESP32-C3 雷达/门磁/SOS、小智语音等全量标准硬件事件 |
| **前端状态与推送** | `GET /api/v1/dashboard/{user_id}`、`WS /ws/events/{user_id}` | 拉取或实时接收设备真机状态、活跃告警时间线、`AgentTrace` 与指标 |
| **复赛 7 场景演示** | `GET /api/v1/scenarios`、`POST /api/v1/scenarios/{scenario_id}/trigger` | 在独立演示会话中触发 7 个场景，外部群通知被抑制 |
| **双向人工闭环** | `POST /api/v1/alerts/{alert_id}/elder-reply`、`POST /api/v1/alerts/{alert_id}/child-action` | 老人回复撤警/遇险升级、子女回拨确认/请求邻居协助 |
| **记忆与授权治理** | `GET /api/v1/weekly-report/{user_id}`、`GET/DELETE /api/v1/memory/{user_id}`、`PATCH /api/v1/consent/{user_id}` | 周报拉取、记忆查看与一键遗忘、分模块守护开关 |
| **可观测与复演** | `GET /health`、`GET /api/v1/metrics`、`POST /api/v1/demo/reset` | openJiuwen 版本校验、省 Token 统计与演示一键复位 |
| **开放生态 MCP** | `POST/GET /mcp`（`src/baijiaan/api/mcp_endpoint.py`） | 标准 Streamable HTTP MCP 远程连接器端点，对外提供 `route_iot_event` / `check_sensor_health` / `get_iot_routing_metrics` 一键调用 |

---

## 7. 项目结构

```text
baijiaan-agent/
├── README.md                          # 复赛总览与快速运行说明
├── LICENSE                            # Apache-2.0 开源协议
├── pyproject.toml / uv.lock           # Python 3.12 + uv 锁定依赖（含 openjiuwen==0.1.21）
├── src/baijiaan/
│   ├── config.py                      # 环境变量与模型/限流配置加载
│   ├── schemas/                       # StandardEvent、ActiveAlert、DeviceStatus、AgentTrace 强类型模型
│   ├── hub/event_hub.py               # 三层事件中枢（Tier-0 硬直达 / Tier-1 快路径与自检 / Tier-2 分派）
│   ├── agents/
│   │   ├── escalation_workflow.py     # 基于 openJiuwen Workflow 的先问后升确定性工作流
│   │   └── guardian_agents.py         # 基于 openJiuwen ReActAgent 的 5 专职智能体 + PromptInjectionGuard
│   ├── memory/store.py                # SQLite 长期记忆库与敏感信息硬脱敏
│   ├── adapters/                      # feishu.py（飞书卡片）、edge_bridge.py（HA 桥接）
│   └── api/                           # app.py（FastAPI + WebSocket）、rate_limit.py（防刷与日限额）
├── hardware/
│   ├── xiaomi_plug_bridge/            # 零依赖米家插座 3 直连云端桥接工具（已真机联调通过）
│   └── esp32_c3_sensor_hub/           # 零依赖 ESP32-C3 一板三用固件（雷达+门磁+SOS 直连云端）
├── frontend/                          # baijiaanApi.js 前端公网联调轻量封装与速查说明
├── ecosystem/ecosystem_report.md      # 生态使用与贡献正式报告（含已上架的 Skill、MCP 连接器与 3 个社区 Issue）
├── ecosystem_assets/                  # 贡献给 Agentic Hub 的 2 项独立通用生态资产源码与单测
├── docs/                              # architecture.md / technical_solution.md / deployment.md / api_contract_v1.md
├── scripts/                           # deploy_ecs.py / verify_public_cloud.py / smoke_test_backend.py 等
└── tests/                             # test_plug_liveness_regression.py 等自动化回归测试
```

---

## 8. openJiuwen 框架的使用位置

| openJiuwen 模块 / 能力 | 项目内具体文件与符号 | 用途 |
|---|---|---|
| `openjiuwen.core.workflow` (`Workflow`, `WorkflowCard`, `Start`, `End`, `WorkflowComponent`, `create_workflow_session`) | `src/baijiaan/agents/escalation_workflow.py` (`build_morning_guard_workflow`)；`src/baijiaan/hub/event_hub.py`；`ecosystem_assets/confirm-then-escalate-skill/scripts/escalation_engine.py` | 编排“先温和确认本人、再按 L1→L4 逐级升级”的确定性守护工作流，并封装为通用 Skill 上架官方 Agentic Hub。 |
| `openjiuwen.core.single_agent` (`ReActAgent`, `ReActAgentConfig`, `AgentCard`) | `src/baijiaan/agents/guardian_agents.py` (`BaiJiaAnAgentBrain._get_agent` / `_invoke_agent`) | 驱动安全研判、方言沟通、回复解析、反诈劝阻与周报生成 5 个专职智能体，并结合 `PromptInjectionGuard` 与优雅降级兜底。 |
| `openjiuwen.core.context_engine` (`ModelContext`) & `openjiuwen.core.session.node` (`Session`) | `src/baijiaan/agents/escalation_workflow.py` (`EvidenceGate` / `Confirm` / `Dispatch`) | 在工作流各确定性节点间传递强类型上下文与会话状态。 |
| `openJiuwen Agentic Hub` 生态标准（`skill` & `agent-mcp`） | `ecosystem_assets/confirm-then-escalate-skill/`、`ecosystem_assets/home-assistant-iot-connector/` | 分级守护 Skill v1.0.0 与 [Home Assistant IoT Connector v1.0.1](https://agentichub.openjiuwen.com/assets/d263ef9674324b39832a5c91e286fe8c?version=1.0.1) 均已在 Agentic Hub 公开上架。连接器通过 `remote-mcp` 提供事件路由、传感器自检和指标查询。 |
