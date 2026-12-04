# 百家安（BaiJiaAn）—— 做老百姓的 Agent

> 首届 **openJiuwen 智能体创新大赛** 复赛作品 · 团队：**百事可安队** · 赛道：**设备互联**
> 定位：从守护空巢老人开始——不用打开，不用学，它懂你的日子。

## 一、项目简介

**百家安**是一款基于 **openJiuwen** 生态构建的无摄像头、多信号居家守护多智能体系统。通过融合智能插座、语音终端及按需加装的门磁/传感器等低成本设备信号（基础硬件参考成本目标 ≤ 300 元），建立个人作息基线；在发现异常时坚持**“先问本人，再分级呼叫”**（音箱/电视方言问候 → 老人手机 → 子女 → 邻居/社区），危险报警（燃气/一氧化碳/烟雾）绕过大模型秒级响应。

## 二、目录结构

```text
baijiaan-agent/
├── src/baijiaan/
│   ├── schemas/           # 统一标准事件与状态数据模型
│   ├── adapters/          # 感知与行动适配器（Home Assistant MCP / 小智语音 / 手机 / 电视 / 飞书）
│   ├── hub/               # 自研事件中枢（规则预筛、紧急直达、定时巡检、设备自检）
│   ├── agents/            # 基于 openJiuwen agent-core 的多智能体与分级呼叫 Workflow
│   ├── memory/            # 长期记忆（个人作息/消费基线、用户画像与反馈学习）
│   └── api/               # FastAPI 后端服务与双模式（真硬件 + 脱敏模拟）控制台接口
├── web/                   # Web 演示控制台与子女端通知视图
├── ecosystem_assets/      # 面向 openJiuwen Agentic Hub 的可复用 Skill / Connector 资产
├── data/                  # 脱敏模拟场景数据
├── scripts/               # 环境验证与辅助脚本
├── docs/                  # 系统架构、技术方案、部署与生态贡献文档
└── tests/                 # 自动化测试与误报/漏报评测
```

## 三、快速上手（环境要求：Python 3.11 或 3.12 + uv）

```bash
# 1. 克隆项目后同步依赖（自动创建 .venv 并安装 openjiuwen）
uv sync

# 2. 复制环境变量模板（如需测试真实大模型调用，填入 API Key）
cp .env.example .env

# 3. 运行 openJiuwen 最小环境验证脚本
uv run python scripts/verify_openjiuwen.py

# 4. 运行全量 11 项后端与真实千问多智能体端到端测试
uv run python scripts/smoke_test_backend.py

# 5. 启动 FastAPI 后端服务（访问 http://127.0.0.1:8000/docs 可视化调试全部接口）
uv run uvicorn baijiaan.api.app:app --host 0.0.0.0 --port 8000

# 6. 硬件端跨城桥接测试（供硬件负责人本地运行）
uv run python -m baijiaan.adapters.edge_bridge --backend http://127.0.0.1:8000 --test
```

## 四、第三方开源依赖与许可声明

- 项目主体以 **Apache-2.0** 协议开源。
- 外部开源系统（如 Home Assistant、小智 `xiaozhi-esp32`）均作为外部独立依赖或标准协议接口接入，不直接合入本仓库源码，确保核心业务逻辑完全原创。
