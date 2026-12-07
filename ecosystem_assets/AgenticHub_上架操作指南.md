# openJiuwen Agentic Hub 通用资产上架操作指南（对齐官方 `/publish-guide` 规范）

> 适用对象：**韦昊 / 谢政茹**（对应复赛评分项「openJiuwen 生态贡献 · 20 分」核心拿分点）。  
> **当前状态（2026-12-07）**：两项资产均已按官方 `openJiuwen-ai/skillhub` 规范打包验证并**成功提交至公开市场进入审核**！
> - 资产 1（连接器）：https://agentichub.openjiuwen.com/assets/d263ef9674324b39832a5c91e286fe8c?version=1.0.0
> - 资产 2（Skill）：https://agentichub.openjiuwen.com/assets/f1dc8a4f72874ff69934c78c732dc3b0?version=1.0.0
>
> 已严格对齐 `https://agentichub.openjiuwen.com/publish-guide` 与 `openJiuwen-ai/skillhub` 实测规则：
> - **`连接器`（`agent-mcp`）**：网页上传包装 `.zip`（含外层 `plugin.yaml`、`icon.png` 及内层 `manifest.json` + `mcp.json` + `token-schema.json` + `README.md` + MCP Server 代码）；
> - **`Skill`**：网页上传**本地文件夹**（文件夹名严格与根级 `SKILL.md` 中的 `name` 一致，不要选 `.zip`）+ 上传本地 `assets/icon.png`。

---

## 资产 1：发布 `home-assistant-iot-connector`（连接器 · `.zip`）

- **发布类型**：选择 **`连接器`**（`公开` → `新连接器（首次发布）`）
- **上传连接器包（zip）**：`D:\aaa1031华为比赛\baijiaan-agent\ecosystem_assets\dist\home-assistant-iot-connector-1.0.0.zip`
- **连接器包名**：`home-assistant-iot-connector`
- **版本号**：`1.0.0`
- **显示名**：`Home Assistant IoT Connector`
- **描述**：`面向 openJiuwen 的 Home Assistant / ESP32 通用物联网接入连接器，内置高危事件 0 token 毫秒级绕过大模型直达、日常传感规则快路径（实测省 80%+ token）与传感器“在线≠在工作”假在线自检。`
- **标签**：`connector, iot, home-assistant, esp32, edge-ai`

---

## 资产 2：发布 `confirm-then-escalate-skill`（Skill · 本地文件夹）

- **发布类型**：选择 **`Skill`**（`公开` → `新 Skill（首次发布）`）
- **Skill 包名**：`confirm-then-escalate-skill`
- **版本号**：`1.0.0`
- **显示名**：`先确认后分级升级守护 Skill`
- **描述**：`基于 openJiuwen Workflow 的“先温和确认本人、再分级超时升级”跨行业通用守护技能（支持遇险词直跳最高级、平安回复自动沉淀基线反馈，杜绝误报打扰）。`
- **标签**：`workflow, escalation, human-in-the-loop, safety`
- **上传 Skill 目录（选文件夹，不要选 zip！）**：`D:\aaa1031华为比赛\baijiaan-agent\ecosystem_assets\confirm-then-escalate-skill`
- **上传 Skill 图标（PNG）**：`D:\aaa1031华为比赛\baijiaan-agent\ecosystem_assets\confirm-then-escalate-skill\assets\icon.png`

---

## 留存复赛证据
1. 提交审核后及审核通过上架后，截高清图存至 `D:\aaa1031华为比赛\过程记录\04_生态贡献证明\`；
2. 复制 2 个资产的公开访问链接（无痕浏览器验证可打开），填入 `ecosystem/ecosystem_report.md` 的 `2.1 贡献的生态资产`。
