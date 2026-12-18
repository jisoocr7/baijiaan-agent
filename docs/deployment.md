# 部署说明

> **参赛作品**：《百家安 —— 做老百姓的 Agent》（百事可安队 · 设备互联赛道）  
> **在线体验公网后端（阿里云杭州 ECS 7×24h 在线）**：`http://47.110.151.209:8000`（Swagger 文档：`http://47.110.151.209:8000/docs`）

---

## 1. 项目简介

**百家安（BaiJiaAn）** 是基于 `openjiuwen==0.1.21` 生态构建的无摄像头多信号居家守护多智能体系统。系统同时支持**脱敏模拟演示模式（无需任何物理硬件即可体验全部 7 大核心场景）**与**真实物理硬件混合接入模式（米家智能插座 3 / Home Assistant + ESP32-C3 雷达/门磁/SOS 节点 + 飞书实时卡片）**。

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
| `FEISHU_WEBHOOK_URL` | 可选 | 空 | 飞书群自定义机器人 Webhook 地址；配置后自动推送真实橙色/红色交互卡片 |
| `HA_BASE_URL` / `HA_ACCESS_TOKEN` | 可选 | `http://127.0.0.1:8123` | Home Assistant 地址与长期访问令牌（供 `edge_bridge.py` / `plug_bridge.py` 使用） |
| `BAIJIAAN_MODE` | 否 | `sim` | 运行模式：`sim`（模拟演示）或 `hybrid`（真硬件 + 模拟双通道） |
| `BAIJIAAN_API_TOKEN` | 可选 | 空 | 若设置，调用 `POST /api/v1/events` 需附带请求头 `X-BaiJiaAn-Token` |

---

## 4. 部署及启动步骤

### 4.1 获取源码

```bash
git clone <仓库地址>
cd baijiaan-agent
```

### 4.2 安装 uv

```bash
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 4.3 同步依赖

```bash
uv sync
```

*(国内服务器如直连 PyPI 较慢，可切换阿里云镜像安装：)*
```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python \
  --index-url https://mirrors.aliyun.com/pypi/simple/ \
  -e . "openjiuwen==0.1.21"
```

### 4.4 配置环境变量

```bash
# Linux / macOS
cp .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```
打开 `.env` 填入 `LLM_API_KEY`（如不填也可直接启动，自动启用本地确定性兜底）与可选的 `FEISHU_WEBHOOK_URL`。

### 4.5 启动后端服务

```bash
# 1. 验证 openJiuwen 0.1.21 环境与工作流引擎
uv run python scripts/verify_openjiuwen.py

# 2. 启动 FastAPI 后端（默认监听 8000 端口）
uv run uvicorn baijiaan.api.app:app --host 0.0.0.0 --port 8000
```
浏览器打开 `http://127.0.0.1:8000/health`，看到 `"status": "ok"` 及 `"openjiuwen_version": "0.1.21"` 即启动成功。

### 4.6 访问前端

- **后端内置在线接口调试台**：访问 `http://127.0.0.1:8000/docs`（或公网 `http://47.110.151.209:8000/docs`）；
- **Web 前端控制台**：后端已启用 `CORS (*)`，前端开发服务器（如 Vite `http://localhost:5173`）通过 `frontend/baijiaanApi.js` 配置 `DEFAULT_BASE_URL` 指向本地或公网后端即可实时联动。

### 4.7 Docker 部署（可选）

当前项目默认推荐使用轻量级 `uv` + `systemd` 部署以适配 2 GiB 边缘/低配云服务器；如需容器化部署，可基于 `python:3.12-slim` 镜像安装 `uv`、执行 `uv sync` 并以 `uvicorn baijiaan.api.app:app --host 0.0.0.0 --port 8000` 启动，挂载 `.env` 与 `data/` 目录即可。

**阿里云公网生产部署（Ubuntu 22.04 + systemd）**：  
本队已将服务 7×24 小时部署至阿里云杭州 ECS（2 vCPU / 2 GiB RAM + 2 GiB Swap，`/opt/baijiaan-agent`，端口 `8000`），并内置跨平台一键热更新脚本 `scripts/deploy_ecs.py`：

```bash
# 打包源码上传、解压并自动重启 baijiaan.service，同时校验公网 /health
uv run python scripts/deploy_ecs.py --host 47.110.151.209
```
*(如需首次同步 `.env`，追加 `--sync-env` 参数，脚本会自动执行 `chmod 600` 保护密钥权限。)*

---

## 5. 核心功能使用说明

### 5.1 使用入口

**远程 MCP 接入**　从 Agentic Hub 下载已公开上架的 [Home Assistant IoT Connector v1.0.1](https://agentichub.openjiuwen.com/assets/d263ef9674324b39832a5c91e286fe8c?version=1.0.1)。在支持 Streamable HTTP 的客户端中导入包内的 `mcp.json`，连接 `http://47.110.151.209:8000/mcp`。可调用 `get_iot_routing_metrics` 检查连接，无需本地运行 Python 服务。
- **公网实测地址**：`http://47.110.151.209:8000/`（返回全部核心入口索引）
- **交互式 Swagger 文档**：`http://47.110.151.209:8000/docs`
- **实时设备与决策状态快照**：`http://47.110.151.209:8000/api/v1/dashboard/elder_001`

### 5.2 体验流程

使用单个服务进程并保留 SQLite 数据文件。混合模式下，真实插座应上报 `is_real_hardware=true`，功率心跳需在 5 分钟内更新。北京时间 04:00 至 12:00，个人基线后 20 分钟起首次符合条件的功率上报触发每日检查。升级至家属通知前再次检查功率数据，断流转入设备检查。离线测试运行 `uv run --frozen python tests/test_guard_integration.py`。真实模型工具验证运行 `uv run --frozen python scripts/verify_ecosystem.py --live`。
1. 访问 `GET /api/v1/scenarios` 查看全部 7 个内置复赛场景；
2. 调用 `POST /api/v1/scenarios/{scenario_id}/trigger` 触发真实 `openJiuwen` 多智能体闭环（配置飞书 Webhook 时同步弹出交互卡片）；
3. 刷新 `GET /api/v1/dashboard/elder_001` 查看更新后的告警时间线、设备状态与 `agent_traces` 轨迹；
4. 调用 `POST /api/v1/alerts/{alert_id}/elder-reply`（模拟老人回一句“我起晚了，好着呢”）体验自动撤警与基线记忆写入；
5. 调用 `GET /api/v1/metrics` 查看规则快路径、紧急直达、护栏拦截及真实省 Token 比例；
6. 演示结束后调用 `POST /api/v1/demo/reset?user_id=elder_001` 一键复原演示瞬态。

### 5.3 预设示例输入

以下为内置 7 大复赛预设演示场景（直接调用 `POST /api/v1/scenarios/{scenario_id}/trigger`）：

| `scenario_id` | 演示核心卖点 |
|---|---|
| `morning_anomaly_no_reply` | 07:10 晨间未烧水 + 音箱方言问候未回应 → 走完 L1→L3 分级升级并推送飞书卡片 |
| `morning_anomaly_elder_ok` | 老人回应“我今天起晚了，好着呢” → 立即解除告警、不打扰子女，演示不计入作息样本 |
| `co_emergency_bypass` | 一氧化碳/燃气报警 → Tier-0 绕过大模型 规则判定目标 `< 5 ms`、0 Token 直达自救播报与飞书红卡 |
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

运行以下命令可一键验证本地回归测试与公网全链路健康度：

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
   可以。系统自动优雅降级为本地预置方言安全兜底话术，全部接口、工作流与硬件上报均可正常运行。
2. **电脑开了系统代理（SOCKS5/HTTP）导致连不上本地 HA 或公网 IP？**  
   `hardware/xiaomi_plug_bridge/plug_bridge.py` 与部署验证脚本均已显式绕过系统代理（`ProxyHandler({})` / `trust_env=False`），开着代理也能稳定直连。
3. **测试米家智能插座时手头只有台灯/手机充电器，功率不到 50W 怎么办？**  
   后端与 `plug_bridge.py` 已统一将通电活动阈值设为 **`>= 5W`**（`5–50W` 标为“低功率通电中”，`>= 50W` 标为“通电烧水中”），插普通台灯即可实时触发活动识别与自动撤警。
4. **ESP32-C3 烧录后串口监视器看不到日志？**  
   请在 Arduino IDE「工具」菜单中勾选 **`USB CDC On Boot: Enabled`**，波特率设为 `115200`；Mac 用户端口请选择 `/dev/cu.usbmodem*`。
