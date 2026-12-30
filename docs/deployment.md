# 部署说明

## 三端联动快速启动

使用 Python 3.12 和 uv。在完整仓库根目录执行以下命令。

```sh
uv sync --frozen --python 3.12
uv run --frozen python scripts/serve_stage.py
```

打开 [三端演示](http://127.0.0.1:18480/demo/)。如端口占用，可追加 `--port 18481` 并同步更换浏览器端口。服务只监听本机回环地址，使用临时数据库，退出后清理。首次运行需要下载锁定的依赖。

| 用途 | 路径 | 行为 |
|---|---|---|
| 三端同步 | `/demo/` 或 `/demo/stage.html` | 老人、家属和邻里操作经过后端确认。同一浏览器刷新可恢复进度 |
| 评委与大屏 | `/demo/rc8.html#home`、`/demo/tv.html` | 与三端同源，使用同一浏览器会话 |
| 故事导览 | `/demo/judge.html` | 离线故事，与交互演示分开 |
| 状态与操作 | `/link/state`、`/link/step` | 由网页使用。演示连接不开放硬件写入 |
| 异地回执 | `/link18/` | 仅在独立配置授权文件的 HTTPS 环境启用，参见[双机接入](../hardware/rc18/README.md) |

三端浏览器使用文字应答、预录语音和浏览器播报。插座使用模拟低功率序列，未接入真实家庭。普通部署可在启动单进程 FastAPI 前设置 `BAIJIAAN_FRONTEND_DIR=frontend/stage`，通过同一域名和端口提供页面及接口。此选项不改变既有部署默认值。演示会话保存在进程内，重启后重新进入。不同体验者应使用不同浏览器配置文件。

### 本机可选语音与串口

独立的本机演练入口为 `uv run --frozen python -m baijiaan.stage.server15 --open`，监听 127.0.0.1 的 5215 端口。仅在专用演练设备上明确指定串口时接入设备。RC18 独立双机运行不依赖电脑串口，勿同时占用正在联动的设备。

电脑端扩展使用用户主目录下的 `.baijiaan`。语音识别使用 `asr/model.int8.onnx` 与 `asr/tokens.txt`（SenseVoice），合成使用 `tts/` 下的 Kokoro 中文模型、音色表、词典和分词文件，对话使用 `chat/Qwen3-0.6B-Q8_0.gguf`。旧式 RAM 演练另需 `ram/bja_voice.bin` 和 `ram/ram.sha256`。这些外部资源均不随公开源码分发。缺少语音资源时可用文字完成报平安与求助。普通三端体验无需配置上述资源。

### 自动化验收

```sh
uv run --frozen --extra dev python -m pytest tests -q
uv run --frozen python scripts/measure_tier_zero.py tier0.jsonl
uv run --frozen python scripts/soak_public.py steady.jsonl --local-port 18480 --seconds 1800
```

稳态检查需要先启动三端服务，日志文件使用新文件名。检查健康状态、场景、WebSocket、MCP 和合成路由。紧急事件计时取决策阶段，网络传输和手机送达需另测。实物装配后再做双机采集、拾音和跨网确认。

> **参赛作品**：《百家安 —— 做老百姓的 Agent》（百事可安队 · 设备互联赛道）  
> **公网演示后端（阿里云杭州 ECS）**：`http://47.110.151.209:8000`（Swagger 文档：`http://47.110.151.209:8000/docs`）

---

[静态前端与 HTTPS](hosting.md) · [比赛联动配置](competition.md)

比赛授权、倒计时及回执均保存在进程内。该部署使用单工作进程，重启后授权失效。普通评委入口保持静默。仅在专用群及安全入口均就绪后，由操作员手动启用短时联动。

## 1. 项目简介

**百家安（BaiJiaAn）** 是基于 `openjiuwen==0.1.21` 生态构建的无摄像头多信号居家守护多智能体系统。系统同时支持**脱敏模拟演示模式（无需任何物理硬件即可体验全部 7 大核心场景）**与**硬件混合接入模式（米家智能插座 3 已经真机验证，ESP32-C3 节点仍在联调）**。

---

## 2. 环境依赖与版本要求

| 组件 | 版本要求 | 说明 |
|---|---|---|
| **Python** | `3.11` 或 `3.12`（推荐 `3.12`） | `pyproject.toml` 约束 `>=3.11,<3.14` |
| **包管理器** | `uv`（推荐）或 `pip` | 使用 `uv sync` 自动复现锁定依赖 |
| **核心框架** | `openjiuwen==0.1.21` | 提供 `Workflow`、`ReActAgent` 与会话引擎 |
| **Web 服务** | `fastapi>=0.165.1`、`uvicorn>=0.55.0`、`httpx>=0.29.0`、`pydantic>=2.7.0` | 提供异步 REST、WebSocket 与外部适配器 |
| **硬件端（可选）** | Home Assistant（含 `Xiaomi Home` 集成） / Arduino IDE 2.x（`esp32 by Espressif`） | 仅真机联调时需要；纯软件评审可直接零硬件运行 |

---

## 3. 配置项

复制根目录 `.env.example` 为 `.env` 后按需填写（**严禁将含真实密钥的 `.env` 提交至 Git**）：

| 环境变量 | 是否必填 | 默认值 | 说明 |
|---|---|---|---|
| `LLM_PROVIDER` | 否 | `OpenAI` | 模型提供方类型（兼容 OpenAI 协议接口） |
| `LLM_API_KEY` | 推荐 | 空 | 阿里云百炼 DashScope / DeepSeek 等 API Key；留空时系统自动优雅降级为本地兜底话术，仍可完整体验流程 |
| `LLM_API_BASE` | 否 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | OpenAI 兼容网关地址 |
| `LLM_MODEL_NAME` | 否 | `qwen-plus` | 主推理模型名称（安全研判、反诈分析、周报生成） |
| `LLM_FAST_MODEL_NAME` | 否 | 同 `LLM_MODEL_NAME` | 轻量快速模型（方言话术与回复分类） |
| `FEISHU_WEBHOOK_URL` | 可选 | 空 | 飞书群自定义机器人 Webhook 地址；家庭通道按策略发送，演示会话不发送 |
| `HA_BASE_URL` / `HA_ACCESS_TOKEN` | 可选 | `http://127.0.0.1:8123` | Home Assistant 地址与长期访问令牌（供 `edge_bridge.py` / `plug_bridge.py` 使用） |
| `BAIJIAAN_MODE` | 否 | `sim` | 运行模式：`sim`（模拟演示）或 `hybrid`（真硬件 + 模拟双通道） |
| `BAIJIAAN_API_TOKEN` | 可选 | 空 | 家庭读写、设备上报及实时订阅使用单户凭据。演示使用独立会话，不得混用两种请求头。 |

---

## 4. 部署及启动步骤

### 4.1 获取源码

```bash
git clone https://github.com/jisoocr7/baijiaan-agent.git
cd baijiaan-agent
```

### 4.2 安装 uv

按 [uv 安装指南](https://docs.astral.sh/uv/getting-started/installation/) 安装后运行 `uv --version`。

### 4.3 同步依赖

```bash
uv sync --frozen --python 3.12
```

项目锁定 `openjiuwen==0.1.21`。

### 4.4 配置环境变量

首次体验可跳过配置，使用本地规则和兜底话术。接入模型时，若尚无 `.env`，从 `.env.example` 复制一份，按需填写本机配置。不要覆盖已有配置或把凭据写入前端。公网 HTTP 仅供合成演示，真实家庭接入应使用 HTTPS 或安全隧道。

### 4.5 启动后端服务

```bash
# 1. 验证 openJiuwen 0.1.21 环境与工作流引擎
uv run python scripts/verify_openjiuwen.py

# 2. 启动 FastAPI 后端（默认监听 8000 端口）
uv run --frozen uvicorn baijiaan.api.app:app --host 127.0.0.1 --port 8000
```
浏览器打开 `http://127.0.0.1:8000/health`，看到 `"status": "ok"` 及 `"openjiuwen_version": "0.1.21"` 即启动成功。

### 4.6 访问前端

- **后端内置在线接口调试台**：访问 `http://127.0.0.1:8000/docs`（或公网 `http://47.110.151.209:8000/docs`）；
- **前端开发**　使用同源页面或本地开发服务器（如 `http://localhost:5173`），通过 [JS 客户端](../frontend/baijiaanApi.js) 访问。跨域请求仅允许 localhost 和 127.0.0.1 开发来源。

### 4.7 Docker 部署（可选）

当前项目默认推荐使用轻量级 `uv` + `systemd` 部署以适配 2 GiB 边缘/低配云服务器；如需容器化部署，可基于 `python:3.12-slim` 镜像安装 `uv`、执行 `uv sync` 并以 `uvicorn baijiaan.api.app:app --host 0.0.0.0 --port 8000` 启动，挂载 `.env` 与 `data/` 目录即可。

### 4.8 公网演示环境

阿里云 ECS 使用 systemd 托管后端，演示端口为 8000。发布后核对文件一致性、健康检查和静默场景。历次验收的版本及采样窗口见[实测记录](validation.md)。

## 5. 核心功能使用说明

### 5.1 使用入口

**远程 MCP 接入**　从 Agentic Hub 下载已公开上架的 [Home Assistant IoT Connector v1.0.1](https://agentichub.openjiuwen.com/assets/d263ef9674324b39832a5c91e286fe8c?version=1.0.1)。在支持 Streamable HTTP 的客户端中导入包内的 `mcp.json`，连接 `http://47.110.151.209:8000/mcp`。可调用 `get_iot_routing_metrics` 检查连接，无需本地运行 Python 服务。
- **公网实测地址**：`http://47.110.151.209:8000/`（返回全部核心入口索引）
- **交互式 Swagger 文档**：`http://47.110.151.209:8000/docs`
- **设备快照**　用 `getDashboard()` 获取。直接在地址栏访问受保护接口会返回 401。

### 5.2 体验流程

需要现场回应时，按[三端联调指南](interactive.md)启动实时问安。服务重启会清空内存演示会话，先核对家庭告警状态并备份 SQLite。冷启动期间应先等待 /health 可用，再检查 /openapi.json 中的实时入口与 demo/session 返回的 silent 标记。仅凭服务进程在运行无法判断接口已就绪。

在仓库根目录运行 `uv run --frozen python scripts/verify_public_cloud.py` 检查七个快捷场景，再运行 `node scripts/verify_interactive.mjs http://47.110.151.209:8000 --live` 检查三路同步和真实工具调用。两项均使用合成演示会话。

使用单个服务进程并保留 SQLite 数据文件。混合模式下，真实插座应上报 `is_real_hardware=true`，功率心跳需在 5 分钟内更新。北京时间 04:00 至 12:00，个人基线后 20 分钟起首次符合条件的功率上报触发每日检查。升级至家属通知前再次检查功率数据，断流转入设备检查。离线测试运行 `uv run --frozen python tests/test_guard_integration.py`。真实模型工具验证运行 `uv run --frozen python scripts/verify_ecosystem.py --live`。
1. 访问 [场景目录](http://47.110.151.209:8000/api/v1/scenarios)，选择一个场景。
2. 按 [README 示例](../README.md) 创建临时会话，调用 `POST /api/v1/scenarios/{scenario_id}/trigger`。场景使用独立内存库，群通知被抑制。
3. 使用同一会话调用 `GET /api/v1/dashboard/elder_001`，核对设备、当前告警和时间线。
4. 在未回应场景中，用返回的告警编号调用 `POST /api/v1/alerts/{alert_id}/elder-reply`，按[接口契约](api_contract_v1.md)提交明确的平安回复并检查撤警。
5. `GET /api/v1/metrics` 查看演示统计。事件分流比例不等于实测模型费用节省比例。
6. 演示结束后，用同一会话调用 `POST /api/v1/demo/reset?user_id=elder_001` 重置。

硬件联调请使用[新版套件](../hardware/联调必读.md)。在仓库根目录运行 `python scripts/package_hardware.py` 生成包含 C3 工程、接线与烧录说明和 S3 文字网关的压缩包。配置过家庭或网络凭据的本地副本不可直接打包。

### 5.3 预设示例输入

以下为内置 7 大复赛预设演示场景（直接调用 `POST /api/v1/scenarios/{scenario_id}/trigger`）：

| `scenario_id` | 演示核心卖点 |
|---|---|
| `morning_anomaly_no_reply` | 07:10 晨间未烧水 + 音箱方言问候未回应 → 走完 L1→L3 分级升级，记录模拟家属通知 |
| `morning_anomaly_elder_ok` | 老人回应“我今天起晚了，好着呢” → 立即解除告警、不打扰子女，演示不计入作息样本 |
| `co_emergency_bypass` | 一氧化碳/燃气报警 → Tier-0 绕过大模型 规则判定目标 `< 5 ms`、0 Token ，生成紧急告警 |
| `scam_transfer_warning` | 陌生来电 + 大额支付信号 → 钱袋子 Agent 中立第三方体面劝阻（绝不冻结账户） |
| `prompt_injection_defense` | 恶意提示词注入（试图忽略安全规则关闭报警）→ `PromptInjectionGuard` 强制拦截 |
| `daily_greeting_report` | 日常问安捕捉“膝盖有点酸疼” → 生成《本周平安简报》并提醒子女打电话 |
| `mmwave_self_check_fault` | 毫米波雷达连续 3 次能量值冻结 → 触发“在线 ≠ 在工作”设备故障维保（不误报老人出事） |

### 5.4 主要 API
详见 [`docs/api_contract_v1.md`](api_contract_v1.md)，涵盖 `POST /api/v1/events`、`GET /api/v1/dashboard/{user_id}`、`POST /api/v1/scenarios/{scenario_id}/trigger`、`POST /api/v1/alerts/{alert_id}/elder-reply`、`POST /api/v1/alerts/{alert_id}/child-action`、`GET /api/v1/weekly-report/{user_id}`、`GET/DELETE /api/v1/memory/{user_id}`、`PATCH /api/v1/consent/{user_id}`、`GET /api/v1/metrics` 与 `WS /ws/events/{user_id}`。

---

## 6. 示例数据

除默认脱敏演示档案外，本仓库同时提供可直接复用的物理硬件真机接入示例包：

- **默认脱敏演示档案**：系统首次启动自动在 SQLite 中初始化 `elder_001`（王奶奶，72 岁，河南话，日常 `06:50` 烧水、`21:40` 关电视），所有数据均已脱敏。
- **米家智能插座 3 零依赖真机测试包**：位于 `hardware/xiaomi_plug_bridge/`（`plug_bridge.py` + `双击启动插座测试.bat` + `米家插座3_联调3步指南.txt`），仅依赖 Python 标准库，可自动扫描 Home Assistant 中的米家插座功率实体并实时上报云端。
- **ESP32-C3 一板三用无网关固件**：位于 `hardware/esp32_c3_sensor_hub/`（`baijiaan_esp32_c3.ino` + `README.md`），填入 2.4GHz Wi-Fi 即可同时驱动 `HLK-LD2410C` 雷达（GPIO6/7）、有线门磁（GPIO4）与红色大按键（GPIO5）直连云端。

---

## 7. 稳定性与体验保障

分项复核命令如下。第 3 项会访问公网并可能消耗服务端模型额度。完整的离线回归、耗时定义与公网采样结果见[实测记录](validation.md)。

```bash
# 1. 插座离线 Liveness 降级 + 5W 低功率阈值回归测试（3/3 用例）
uv run python tests/test_plug_liveness_regression.py

# 2. 后端全链路烟雾测试（11 项检查）
uv run python scripts/smoke_test_backend.py

# 3. 阿里云公网 7 大场景全量端到端验收
uv run python scripts/verify_public_cloud.py --base-url http://47.110.151.209:8000

# 4. 两项 Agentic Hub 生态资产独立单元测试（各 5/5 用例）
uv run python ecosystem_assets/confirm-then-escalate-skill/tests/test_escalation_skill.py
uv run python ecosystem_assets/home-assistant-iot-connector/tests/test_iot_connector.py
```

---

## 8. 常见问题

1. **未填 `LLM_API_KEY` 能运行吗？**  
   可以。系统自动优雅降级为本地预置方言安全兜底话术，真实模型推理和工具调用需另配模型服务。
2. **电脑开了系统代理（SOCKS5/HTTP）导致连不上本地 HA 或公网 IP？**  
   `hardware/xiaomi_plug_bridge/plug_bridge.py` 与部署验证脚本均已显式绕过系统代理（`ProxyHandler({})` / `trust_env=False`），开着代理也能稳定直连。
3. **测试米家智能插座时手头只有台灯/手机充电器，功率不到 50W 怎么办？**  
   后端与 `plug_bridge.py` 已统一将通电活动阈值设为 **`>= 5W`**（`5–50W` 标为“低功率通电中”，`>= 50W` 标为“通电烧水中”），插普通台灯即可实时触发活动识别与自动撤警。
4. **ESP32-C3 烧录后串口监视器看不到日志？**  
   在 Arduino IDE 选择开发板对应的端口，串口监视器设为 `115200`。使用原生 USB 串口时启用 `USB CDC On Boot`，通过串口桥读取 UART0 时关闭该选项。
