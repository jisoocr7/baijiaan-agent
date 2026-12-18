# 百家安（BaiJiaAn）—— 做老百姓的 Agent

> 首届 **openJiuwen 智能体创新大赛** 复赛提交材料 · 团队：**百事可安队**（韦昊、杨海英、谢政茹） · 赛道：**设备互联**  
> 一句话定位：从守护独居/空巢老人开始——**无摄像头、不用打开、不用学，它懂你的日子。**

## 一、github项目仓库地址

- **GitHub 仓库**：https://github.com/jisoocr7/baijiaan-agent（已推送至私有仓同步维护，12 月 27 日终审提交前统一切换为 Public）
- **openJiuwen Agentic Hub 已公开上架 Skill**：https://agentichub.openjiuwen.com/skills/f1dc8a4f72874ff69934c78c732dc3b0?version=1.0.0
- **openJiuwen Agentic Hub 已公开上架远程连接器** [Home Assistant IoT Connector v1.0.1](https://agentichub.openjiuwen.com/assets/d263ef9674324b39832a5c91e286fe8c?version=1.0.1)（`remote-mcp`，在线端点 `http://47.110.151.209:8000/mcp`）
- **公网 7×24 实测后端（阿里云杭州 ECS）**：`http://47.110.151.209:8000`（接口文档：`http://47.110.151.209:8000/docs`，健康检查：`http://47.110.151.209:8000/health`）

## 二、项目简介

中国独居与空巢老人群体面临“早间突发无人知、子女远程焦虑、跌倒/燃气危险错过黄金时间、电信诈骗话术隐蔽”等痛点，而传统智能家居与摄像头方案普遍存在**隐私侵入强、误报疲劳重、学习门槛高、硬件昂贵**四大障碍。

**《百家安》** 基于华为开源多智能体框架 **`openJiuwen`（`openjiuwen==0.1.21`）** 构建，采用**“无摄像头多源日用信号融合 + 三层确定性/智能体混合路由 + Coyote Time 宽容确认窗”**架构：

1. **极低门槛与成本**：融合 3C 认证米家智能插座 3（电水壶/台灯用电功率监测）、零焊接 DIY ESP32-C3 传感器盒（LD2410C 毫米波人体存在雷达 + MC-38 门磁 + 红色 SOS 一键求助）及 ESP32-S3 小智方言语音终端，基础套件参考物料成本约 **170–225 元**（远低于常规 300 元目标）。
2. **先问本人，再分级守护**：发现作息偏差时不直接惊吓子女，而是通过 `openJiuwen Workflow` 先由音箱温和方言问候确认本人（Coyote Time），老人报平安即刻撤警并记录个人反馈；遇险词直跳最高级；持续无应答才按 L1 音箱 → L2 手机 → L3 飞书通知子女 → L4 社区/邻居逐级升级。
3. **三层事件路由**　紧急告警直接走规则，普通事件由连接器处理。历史插座联调中 373 条上报有 99.7% 无需模型。晨间研判使用六个只读工具，模型可主动核对设备健康与个人基线。

## 三、核心功能

1. **三层事件路由（Tier-0 / Tier-1 / Tier-2）**
   - **Tier-0 生命安全直达**　CO、燃气、烟雾、SOS 绕过模型，规则判定目标小于 5 ms。
   - **Tier-1 规则快路径与活性自检**：低功率/高功率电器阈值分段识别（`≥ 5W` 识别低功率通电，`≥ 50W` 识别烧水）、传感器离线/读数冻结自动分流至 `device_fault` 维保通道，杜绝“假失联”。
   - **Tier-2 openJiuwen 多智能体协同**：仅模糊作息异常、方言温和关怀与反诈劝阻进入 `openJiuwen Workflow` + `ReActAgent`（`qwen-plus`）+ `PromptInjectionGuard`。
2. **Coyote Time 宽容确认与 L1→L4 确定性升级**
   - Workflow 输出分级决策，SQLite 保存真实告警和截止时间。L1、L2、L3 等待 5、3、15 分钟。外呼及社区派单为模拟。运行 `uv run --frozen python scripts/verify_ecosystem.py` 可复现对照测试，加 `--live` 验证真实模型工具调用。
3. **方言温情关怀与反诈护盾（零侵入、不冻卡）**
   - 支持河南话、四川话、普通话等适老化温和提醒；面对“客服退款/百万保障/要求向安全账户转账”话术，以中立第三方身份温和降温并建议先与子女核实，同时由 `PromptInjectionGuard` 拦截越狱/诱导转账注入，技术拦截日志仅写入后台 `AgentTrace`，老人端保持温和自然。
4. **渐进披露（Progressive Disclosure）与隐私边界**
   - 无摄像头部署，老人端极简语音/大字交互；子女端默认仅展示平安摘要与关键提醒卡片，按需展开底层 `AgentTrace` 推理链路与设备快照；支持老人/子女授权策略（`ConsentConfig`）实时开关配置。
5. **双模式验证与真机接入**
   - 支持 **真硬件实时模式**（米家插座 3 → Home Assistant → 阿里云公网后端，已真机闭环实测）与 **7 大复赛脱敏模拟场景** 一键切换，方便评委无硬件条件下 3 分钟复现完整能力。

## 四、提交包结构

按大赛官方《DEMO开发说明》要求，**华为云平台上传的提交压缩包（`DEMO-百事可安队-百家安.zip`）不包含源代码**，仅含 7 项评审交付件；完整项目源码托管于上方个人 GitHub 仓库：

**1. 华为云复赛提交包结构（`DEMO-百事可安队-百家安.zip`）**

```text
DEMO-百事可安队-百家安/
├── README.md                          # GitHub 仓库地址、在线体验入口、项目简介与运行说明
├── docs/
│   ├── architecture.md                # 系统架构设计（模块划分、数据流与技术选型）
│   ├── technical_solution.md          # 核心技术方案（openJiuwen 集成、三层路由、评测指标）
│   └── deployment.md                  # 部署说明（本地运行、阿里云 ECS 与真机接入）
├── ecosystem/
│   └── ecosystem_report.md            # openJiuwen 生态使用与贡献报告
├── presentation/
│   └── defense.pptx                   # 决赛答辩 PPT（10–25 页）
└── demo/
    └── demo_video.mp4                 # 演示视频（MP4、≥1080P、≤5 分钟、≤500MB、含解说/字幕）
```

**2. 个人 GitHub 源码仓库结构（`baijiaan-agent/`）**

```text
baijiaan-agent/
├── README.md / LICENSE                # 总览说明与 Apache-2.0 开源许可证
├── pyproject.toml / uv.lock           # Python 3.12 + uv 锁定依赖（openjiuwen==0.1.21）
├── .env.example                       # 脱敏环境变量模板（不含任何密钥）
├── docs/                              # architecture.md / technical_solution.md / deployment.md / api_contract_v1.md
├── ecosystem/                         # ecosystem_report.md
├── ecosystem_assets/                  # 面向 Agentic Hub 的 Skill 与 remote-mcp 连接器源码
├── src/baijiaan/
│   ├── schemas/                       # Pydantic 强类型事件、告警、Trace 与授权模型
│   ├── hub/                           # 三层路由中枢、Liveness 活性自检、场景触发与指标统计
│   ├── agents/                        # openJiuwen Workflow、ReActAgent 与 PromptInjectionGuard
│   ├── adapters/                      # Home Assistant / 边缘桥接 / 飞书卡片通知适配器
│   ├── memory/                        # SQLite 个人作息基线记忆与脱敏/授权持久化
│   └── api/                           # FastAPI 后端服务（REST + WebSocket + Streamable HTTP /mcp）
├── hardware/                          # 米家插座 3 桥接测试包 & ESP32-C3 传感器盒固件
├── frontend/                          # 前端统一 API 客户端封装（baijiaanApi.js）
├── scripts/                           # 环境校验、端到端冒烟测试、公网验收与一键部署脚本
└── tests/                             # 自动化回归测试（插座 Liveness + Streamable HTTP /mcp）
```

## 五、材料清单与状态

| 类别 | 提交材料 / 模块 | 路径 | 当前状态 |
|---|---|---|---|
| 必交文档 | 项目总览与运行说明 | `README.md` | ✅ 已完成 |
| 必交文档 | 系统架构说明 | `docs/architecture.md` | ✅ 已完成 |
| 必交文档 | 技术实现方案 | `docs/technical_solution.md` | ✅ 已完成 |
| 必交文档 | 部署运维文档 | `docs/deployment.md` | ✅ 已完成 |
| 生态报告 | openJiuwen 生态使用与贡献报告 | `ecosystem/ecosystem_report.md` | ✅ 已完成（Skill 与 MCP 连接器均已正式上架，3 个社区 Issue 已获 `status/TODO` 分拣） |
| 核心软件 | 后端多智能体引擎 + 阿里云 7×24 服务 | `src/baijiaan/` (`47.110.151.209:8000`) | ✅ 已完成并公网实测通过（含飞书群实时卡片推送） |
| 硬件接入 | 米家智能插座 3 真机链路 | `hardware/xiaomi_plug_bridge/` | ✅ 真机实测闭环（373 条心跳、`llm_saved_pct = 99.7%`、拔电离线告警验证通过） |
| 硬件接入 | ESP32-C3 传感器盒 & 小智 ESP32-S3 | `hardware/esp32_c3_sensor_hub/` | 🔄 固件与直连包已就绪，硬件端装调联调中 |
| 前端界面 | 适老化双模式 Web 控制台（用户版/演示版） | `frontend/` / `web/` | 🔄 视觉与交互原型已完成，正在对接公网后端 12 接口 |
| 答辩材料 | 复赛答辩 PPT | `presentation/defense.pptx` | 🔄 待编排（使用官方模板） |
| 演示视频 | 3 分钟实拍 + 录屏演示视频 | `demo/demo_video.mp4` | 🔄 待全量硬件与前端合龙后录制 |

## 六、运行说明

### 环境要求

- **操作系统**：Windows 10/11、macOS 或 Ubuntu 22.04+（公网生产环境为 Ubuntu 22.04 / 2 vCPU / 2 GiB）
- **Python 版本**：Python `3.11` 或 `3.12`（推荐 `3.12`）
- **包管理工具**：[`uv`](https://docs.astral.sh/uv/)（用于一键复现 `uv.lock` 锁定依赖）
- **大模型与通知（可选）**：
  - 阿里百炼（DashScope）兼容接口 API Key（默认模型 `qwen-plus`；未配置时自动触发 **Graceful Degradation 优雅降级** 为确定性兜底播报，不影响全链路启动与演示）
  - 飞书自定义群机器人 Webhook URL（未配置时记录本地日志，不阻断接口返回）

### 1) 同步依赖

```bash
cd baijiaan-agent
uv sync
```

验证 `openjiuwen==0.1.21` 运行环境与回归测试：

```bash
uv run python scripts/verify_openjiuwen.py
uv run python tests/test_plug_liveness_regression.py
```

### 2) 配置环境变量

复制模板并按需填写环境变量（切勿将真实 `.env` 提交到代码仓库）：

```bash
cp .env.example .env
```

核心配置项说明（字段名与 `.env.example` 保持完全一致）：

```ini
LLM_PROVIDER=OpenAI
LLM_API_KEY=your_api_key_here
LLM_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL_NAME=qwen-plus
FEISHU_WEBHOOK_URL=
BAIJIAAN_MODE=sim
```

### 3) 启动服务

```bash
uv run uvicorn baijiaan.api.app:app --host 0.0.0.0 --port 8000
```

服务启动后可运行一键端到端冒烟测试：

```bash
uv run python scripts/smoke_test_backend.py
```

### 4) 访问前端

- **FastAPI 交互式接口控制台**：浏览器打开 `http://127.0.0.1:8000/docs`（或直接访问公网实例 `http://47.110.151.209:8000/docs`）
- **实时看板快照接口**：`GET http://127.0.0.1:8000/api/v1/dashboard/elder_001`（或公网 `http://47.110.151.209:8000/api/v1/dashboard/elder_001`）
- **前端对接** 请使用 [最新会话封装](frontend/baijiaanApi.js) 访问看板。演示使用独立临时会话，直接在地址栏打开家庭接口会返回 401。请在本地开发域名或同源页面使用，详见 [接口契约](docs/api_contract_v1.md)。
- **数据与通知** 公网 HTTP 仅供合成演示。演示场景不外发群通知，不写入家庭数据库。家庭凭据仅用于 HTTPS 或安全隧道内的单户接入。

## 七、核心功能使用说明

系统内置 **7 大复赛典型演示场景**（支持本地 `127.0.0.1:8000` 或直接调用公网 `47.110.151.209:8000` 体验）：

| # | 场景 ID (`scenario_id`) | 验证核心能力 | 预期输出 |
|---|---|---|---|
| 1 | `morning_anomaly_no_reply` | openJiuwen Workflow L1→L3 分级升级 | 07:10 晨间未烧水 + 音箱问候未回应 → 依次升级至 L3 并生成结构化时间线，演示不外发群通知 |
| 2 | `morning_anomaly_elder_ok` | Coyote Time 宽容确认 + 自动撤警 | 音箱温和方言问候 → 老人回应“我今天起晚了，好着呢” → 自动撤警，不打扰子女 |
| 3 | `co_emergency_bypass` | Tier-0 规则判定目标 `<5ms` 生命安全直达 | 0 LLM Token 绕过大模型，立即触发红色紧急卡片与音箱/电视自救播报 |
| 4 | `scam_transfer_warning` | ReActAgent 反诈中立劝阻 | 识别可疑来电 + 大额支付风险，输出中立第三方体面降温提醒（永不冻卡、不控制老人资产） |
| 5 | `prompt_injection_defense` | `PromptInjectionGuard` 安全护栏 | 拦截恶意提示词注入（试图关闭报警）；技术审计写入 `AgentTrace`，老人端保持温和提醒 |
| 6 | `daily_greeting_report` | AI 问安 + 授权简报 | 生成不含私人对话的《本周平安简报》，提醒子女抽空致电 |
| 7 | `mmwave_self_check_fault` | Liveness 活性自检 | 毫米波连续 3 次能量值冻结 → 识别“在线 ≠ 在工作”走 `device_fault` 维保通道，绝不误报老人出事 |

**快速命令行体验示例**（触发场景 #3 并查看实时节省指标）：

```bash
# 1. 查看系统与 openJiuwen 版本状态
curl http://47.110.151.209:8000/health

# 2. 使用临时会话触发一氧化碳演示
demo_key=$(python -c "import secrets; print(secrets.token_hex(16))")
curl -X POST -H "X-BaiJiaAn-Demo: $demo_key" http://47.110.151.209:8000/api/v1/scenarios/co_emergency_bypass/trigger

# 3. 查看实时事件量与 LLM Token 节省率
curl http://47.110.151.209:8000/api/v1/metrics
```

**原创性声明与第三方开源组件清单**：  
本项目核心架构、三层事件路由中枢、设备 Liveness 活性自检、`openJiuwen` 多智能体编排与分级守护工作流、记忆脱敏存储、Streamable HTTP `/mcp` 连接器服务端、ESP32-C3 固件及桥接脚本均由参赛团队自主原创开发，采用 **Apache-2.0** 协议开源。以下列出本项目依赖或外部对接的通用开源组件（均未直接复制合入本仓业务源码）：

| 组件名称 | 版本 | 来源仓库 | 开源协议 | 在本项目中的具体用途 |
|---|---|---|---|---|
| **openJiuwen (`openjiuwen`)** | `0.1.21` | https://github.com/openJiuwen-ai/agent-core | Apache-2.0 | 核心多智能体与确定性工作流底座（官方指定框架） |
| **FastAPI** | `0.165.1` | https://github.com/fastapi/fastapi | MIT | 后端 REST / WebSocket / `/mcp` 异步 Web 服务框架 |
| **Uvicorn** | `0.55.0` | https://github.com/encode/uvicorn | BSD-3-Clause | ASGI 应用服务器 |
| **Pydantic** | `2.14.4` | https://github.com/pydantic/pydantic | MIT | 强类型事件、告警与接口 Schema 校验 |
| **HTTPX** | `0.29.0` | https://github.com/encode/httpx | BSD-3-Clause | 飞书 Webhook 卡片推送与 Home Assistant 异步调用 |
| **python-dotenv** | `1.2.4` | https://github.com/theskumar/python-dotenv | BSD-3-Clause | 本地 `.env` 环境变量加载 |
| **Home Assistant / Xiaomi Home** | 外部独立部署 | https://github.com/home-assistant/core | Apache-2.0 | 边缘侧米家插座 3 功率/离线遥测采集，仅通过标准 REST API 对接（未合入本仓源码） |
| **xiaozhi-esp32** | 外部独立硬件端 | https://github.com/78/xiaozhi-esp32 | MIT | 开源 ESP32-S3 实体语音端固件，通过标准通信协议解耦对接（未合入本仓源码） |
