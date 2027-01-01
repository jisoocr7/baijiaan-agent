# 百家安 · BaiJiaAn

![百家安，早上没烧水，先问一声。窗边的水壶连着智能插座。](docs/assets/morning.svg)

**[家庭联络、安卓通知和拨号](docs/contact.md) · [小安实时问安与三端联调](docs/interactive.md) · [飞书联动](docs/competition.md) · [体验接口](http://47.110.151.209:8000/docs) · [查看实测](docs/validation.md) · [系统架构](docs/architecture.md) · [前端接入](docs/api_contract_v1.md) · [生态贡献](ecosystem/ecosystem_report.md)**

百家安用水壶用电、门磁开合等日常信号，帮助独居老人和家人保持联系。家里无需安装摄像头。遇到作息变化，系统先向本人确认。遇到明确求救，系统直接告警。

首届 openJiuwen 智能体创新大赛 · 设备互联赛道 · **百事可安队**（韦昊、杨海英、谢政茹）

[公开源码](https://github.com/jisoocr7/baijiaan-agent) · Python 3.11–3.13 · openJiuwen 0.1.21 · Apache-2.0

## 本机体验

在仓库根目录运行 `uv run --frozen --python 3.12 python scripts/serve_stage.py`，或在 Windows 双击 `start-stage.cmd`。启动后打开[三端联动](http://127.0.0.1:18480/demo/)。演示使用隔离家庭和模拟设备输入，不读取家庭配置，不向真实设备、群聊或外部模型发送消息。

1. 选择「晨间问安」，在老人端点小安，输入「我没事」。确认子女端同步更新。
2. 再次问安，点击「求助」。刷新后在子女端核对求助仍然存在。
3. 恢复日常后，在更多场景选择晨间未回应。由子女端跟进，模拟回拨未接通，请邻里协助并记录结果。家属核实后结案。

[电视大屏](http://127.0.0.1:18480/demo/tv.html)和[评委端](http://127.0.0.1:18480/demo/rc8.html#home)使用同一浏览器的演示状态。另一个浏览器可独立体验。具体配置见[部署说明](docs/deployment.md)和[双机固件](hardware/rc18/README.md)。

### 接口联调与家庭留言

在仓库根目录执行 `uv run --frozen --python 3.12 python scripts/serve_rc9.py`。打开[家庭守护演示台](http://127.0.0.1:18479/demo/demo.html)，选择「可疑来电」或「晨间未回应」，再进入「家人提醒」查看处理进度。演示使用临时家庭，关闭外部模型和群通知。

打开[五步联调](http://127.0.0.1:18479/lab/index.html)，点击「运行完整流程」，可以核对成员配对、家庭留言、邻居拒绝、转请其他亲友和家属结案。详见[前后端联调指南](docs/rc9.md)。

## 没烧水，下一步怎么做？

> 王奶奶平时早上 6:50 左右烧水。今天到了 7:10，插座还没有用电记录。

| 新线索 | 百家安的判断与动作 |
|---|---|
| 插座掉线，或传感器自检失败 | 标记设备故障，暂停用这条读数推断老人活动。 |
| 设备正常，今天的作息偏离个人习惯 | 先问候。听到“今天起晚了，我没事”就撤警。只听到“我在呢”则继续确认。 |
| 仍未得到回应 | 按音箱问候、电话确认、家属提醒、社区协助的顺序升级，保留每一步的时间和依据。 |
| 收到 SOS 或一氧化碳报警 | 直接触发最高级别告警，跳过等待和模型推理。 |

### 三条处理路径

- **紧急直达 · Tier-0**　[事件中枢](src/baijiaan/hub/event_hub.py)用规则处理 CO、燃气、烟雾和 SOS，不消耗模型 Token。
- **设备快路径 · Tier-1**　[设备连接器](ecosystem_assets/home-assistant-iot-connector/)检查在线状态、数据新鲜度和自检结果。历史真机插座联调记录中，373 条上报有 99.7% 无需调用模型。
- **需要研判 · Tier-2**　[openJiuwen 智能体](src/baijiaan/agents/)通过只读工具核对设备健康和个人基线，再由 Workflow 管理等待、撤警与升级。模型不可用时保留规则和预设提示。

[技术方案](docs/technical_solution.md) · [分级工作流](src/baijiaan/agents/escalation_workflow.py) · [部署说明](docs/deployment.md)

## 实测速览

2026 年 12 月 20 日 · [测试方法、版本和分项数据](docs/validation.md)

| 观察项 | 结果 | 范围 |
|---|---:|---|
| 智能体最终分支 | **180 / 180** | 固定合成集，离线与接入千问分别通过，含 40 条紧急求助 |
| 本地紧急直达 | **500 / 500** | 全部进入 L4，模型调用 0 次，推送回调启动 P95 为 0.5888 ms |
| 公网稳态 | **1,448 / 1,448** | `313dd6d`，30 分钟，181 轮 × 8 项 |
| 三端交互回归 | **74 + 15 项通过** | 包含基础功能及独立回归，另用 Edge 三个标签页验证同步、刷新和断线恢复 |
| 12 月 20 日公网验收 | **七个场景和实时问安通过** | `691e854`，三端同步、家属处置、静默回执、MCP 与断线恢复通过，60 秒短测 56/56 |
| 12 月 19 日公网验收 | **连续 2 轮通过** | `b1e5ddb`，每轮 7 个场景、17 条实时事件、3 个 MCP 工具，另有 60 秒短测 56/56 |

合成集用于回归，不能据此估计真实家庭中的准确率。本地回调启动时间不含设备采集、网络或手机送达。

### 比赛联动与网页入口

[前端接入指南](docs/competition.md) · [检查网页发布状态](http://47.110.151.209:8000/api/v1/frontend/status) · [静态托管与 HTTPS](docs/hosting.md)

评委体验保持静默。授权联动时，家属可追踪同一条告警的求助、接手和结案通知，页面区分发送中、已受理、失败和未发送。三张卡片已在本机模拟通道通过验证。公网发布版本由服务端配置决定，真机家属通道独立使用 HTTPS 和限时授权。

## 试一次紧急直达

公网提供[健康检查](http://47.110.151.209:8000/health)和 [Swagger 接口文档](http://47.110.151.209:8000/docs)。下面的示例只用 Python 标准库，保存为 `demo.py` 后执行 `python demo.py`，无需硬件、家庭凭据或模型密钥。

```python
import json
import secrets
from urllib.request import Request, urlopen

base = "http://47.110.151.209:8000"
headers = {"X-BaiJiaAn-Demo": secrets.token_hex(16)}
scenario = "co_emergency_bypass"
request = Request(f"{base}/api/v1/scenarios/{scenario}/trigger",
                  headers=headers, method="POST")
with urlopen(request, timeout=30) as response:
    result = json.load(response)
    print(response.status, result["route"], result["feishu_notified"])
```

预期输出为 `200 urgent_bypass_llm False`，表示请求成功、跳过模型、本次没有发送飞书通知。

公网使用 HTTP，仅限合成数据。普通演示会话相互隔离，不向飞书群发送通知。请勿输入真实身份、健康数据或凭据。

<details>
<summary><strong>切换场景</strong> · 修改上面的 scenario，观察处理结果。可用场景以当前服务的 /api/v1/scenarios 为准</summary>

| 场景 ID | 观察重点 |
|---|---|
| `morning_anomaly_no_reply` | 无人回应，演示时间推进到 L3 家属确认 |
| `morning_anomaly_elder_ok` | 本人明确报平安，停止升级 |
| `co_emergency_bypass` | 一氧化碳告警触发 L4 |
| `scam_call_warning` | 模拟收到可疑来电标记，按授权提醒家属回拨核实 |
| `scam_transfer_warning` | 提醒暂停可疑转账并核实，不操作账户 |
| `prompt_injection_defense` | 拦截试图关闭告警的指令 |
| `daily_greeting_report` | 按授权生成问安摘要 |
| `mmwave_self_check_fault` | 自检失败，转入设备维护 |

</details>

### 本地运行

安装 [uv](https://docs.astral.sh/uv/) 后执行以下命令。默认可用本地兜底路径，真实模型配置见[部署说明](docs/deployment.md)。

```bash
git clone https://github.com/jisoocr7/baijiaan-agent.git
cd baijiaan-agent
uv sync --frozen --python 3.12
uv run --frozen uvicorn baijiaan.api.app:app --host 127.0.0.1 --port 8000
```

打开 [本地接口文档](http://127.0.0.1:8000/docs)，将示例中的 `base` 改为 `http://127.0.0.1:8000` 即可在本机验证。

### 接入进度

| 模块 | 当前可用能力 |
|---|---|
| [前端客户端](frontend/baijiaanApi.js) | HTTP 与 WebSocket 已通过公网验收。家庭版和演示版界面仍在联调。遇到 401 请看[会话说明](docs/api_contract_v1.md)。 |
| [米家智能插座 3](hardware/xiaomi_plug_bridge/) | 已完成插座、Home Assistant 与云端的真机联调。其他设备仍在联调。[下载硬件联调包](https://raw.githubusercontent.com/jisoocr7/baijiaan-agent/main/hardware/kits/baijiaan-hardware.zip) · [接线与烧录](hardware/esp32_c3_sensor_hub/) · [小智 S3 文字网关](hardware/xiaozhi_s3/)。 |
| 通知与协助 | 支持家庭通道的飞书通知。[比赛联动](docs/competition.md)使用独立测试群，需操作员授权，可查询告警、接手和结案回执。电话外呼和社区派单为模拟流程，不能代替真实救援服务。 |

## 在 Agentic Hub 复用

| 已上架资产 | 用途 | 本仓内容 |
|---|---|---|
| [Confirm then Escalate · v1.0.0](https://agentichub.openjiuwen.com/skills/f1dc8a4f72874ff69934c78c732dc3b0?version=1.0.0) | 把确认、超时与升级编排为可复用的 Skill | [源码与测试](ecosystem_assets/confirm-then-escalate-skill/) |
| [Home Assistant IoT Connector · v1.0.1](https://agentichub.openjiuwen.com/assets/d263ef9674324b39832a5c91e286fe8c?version=1.0.1) | 通过 [MCP 端点](http://47.110.151.209:8000/mcp)路由设备事件、检查健康、读取统计 | [源码与测试](ecosystem_assets/home-assistant-iot-connector/) |

[生态报告](ecosystem/ecosystem_report.md)收录了框架使用对照、复现命令和 3 个社区 Issue。

## 参赛材料与开源许可

<details>
<summary>华为云提交包与 GitHub 源码目录</summary>

按大赛官方《DEMO开发说明》要求，**华为云平台上传的提交压缩包（`DEMO-百事可安队-百家安.zip`）不包含源代码**，仅含 7 项评审交付件；完整项目源码托管于[公开仓库](https://github.com/jisoocr7/baijiaan-agent)。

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
├── hardware/                          # 插座桥接、C3 采集及 rc18 双机固件
├── frontend/                          # stage 三端联动及大屏、家庭看板、成员联调与 API 客户端
├── scripts/                           # 环境校验、端到端冒烟测试、公网验收与一键部署脚本
└── tests/                             # 自动化回归测试（插座 Liveness + Streamable HTTP /mcp）
```

答辩文件与演示视频单独随参赛包交付。补充验证数据保留在源码仓库的 [实测记录](docs/validation.md) 中。

</details>

### 原创性声明与第三方开源组件

本项目核心架构、三层事件路由中枢、设备 Liveness 活性自检、`openJiuwen` 多智能体编排与分级守护工作流、记忆脱敏存储、Streamable HTTP `/mcp` 连接器服务端、ESP32-C3 固件及桥接脚本均由参赛团队自主原创开发，采用 [Apache-2.0](LICENSE) 协议开源。以下列出本项目依赖或外部对接的通用开源组件（均未直接复制合入本仓业务源码）：

| 组件名称 | 版本 | 来源仓库 | 开源协议 | 在本项目中的具体用途 |
|---|---|---|---|---|
| **openJiuwen (`openjiuwen`)** | `0.1.21` | https://github.com/openJiuwen-ai/agent-core | Apache-2.0 | 核心多智能体与确定性工作流底座（官方指定框架） |
| OkHttp | 3.14.9 | https://github.com/square/okhttp | Apache-2.0 | 安卓端 HTTPS 联络和 WSS 双向语音 |
| Okio | 1.17.2 | https://github.com/square/okio | Apache-2.0 | 安卓端语音字节流与网络缓冲 |
| **FastAPI** | `0.165.1` | https://github.com/fastapi/fastapi | MIT | 后端 REST / WebSocket / `/mcp` 异步 Web 服务框架 |
| **Uvicorn** | `0.55.0` | https://github.com/encode/uvicorn | BSD-3-Clause | ASGI 应用服务器 |
| **Pydantic** | `2.14.4` | https://github.com/pydantic/pydantic | MIT | 强类型事件、告警与接口 Schema 校验 |
| **HTTPX** | `0.29.0` | https://github.com/encode/httpx | BSD-3-Clause | 飞书 Webhook 卡片推送与 Home Assistant 异步调用 |
| **python-dotenv** | `1.2.4` | https://github.com/theskumar/python-dotenv | BSD-3-Clause | 本地 `.env` 环境变量加载 |
| **python-multipart** | `0.0.34` | https://github.com/Kludex/python-multipart | Apache-2.0 | 解析家庭语音留言上传的表单和音频附件 |
| **FFmpeg / ffprobe** | 外部程序，实测 `9.0.2` | https://github.com/FFmpeg/FFmpeg | 实测构建为 GPL-3.0-or-later | 调用本机 ffprobe 校验留言的编码和时长，仓库不分发二进制程序 |
| **Home Assistant / Xiaomi Home** | 外部独立部署 | https://github.com/home-assistant/core | Apache-2.0 | 边缘侧米家插座 3 功率/离线遥测采集，仅通过标准 REST API 对接（未合入本仓源码） |
| **xiaozhi-esp32** | 外部独立硬件端 | https://github.com/78/xiaozhi-esp32 | MIT | 开源 ESP32-S3 实体语音端固件，通过标准通信协议解耦对接（未合入本仓源码） |
| Arduino-ESP32 | 3.3.13 | https://github.com/espressif/arduino-esp32 | LGPL-2.1 | 双机开发板支持及无线通信 |
| ESP-SR | 2.6.2 | https://github.com/espressif/esp-sr | Espressif MIT，仅限乐鑫产品 | S3 本地命令词识别，模型单独获取 |
| pySerial | 3.5 | https://github.com/pyserial/pyserial | BSD | 可选串口采集 |
| esptool | 5.3.1 | https://github.com/espressif/esptool | GPL-2.0-or-later | 可选主机临时联调工具 |
| sherpa-onnx | 2.0.4 | https://github.com/k2-fsa/sherpa-onnx | Apache-2.0 | 可选电脑端语音识别及合成 |
| llama-cpp-python | 0.3.38 | https://github.com/abetlen/llama-cpp-python | MIT | 可选电脑端本地文本对话 |
