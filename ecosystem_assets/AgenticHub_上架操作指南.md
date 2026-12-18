# openJiuwen Agentic Hub 通用资产上架操作指南（对齐官方 `/publish-guide` 规范）

> 适用对象：**韦昊 / 谢政茹**（对应复赛评分项「openJiuwen 生态贡献 · 20 分」核心拿分点）。  
> **当前状态（2026-12-19）**　两项资产均已在 Agentic Hub 公开上架。
> - [Home Assistant IoT Connector v1.0.1](https://agentichub.openjiuwen.com/assets/d263ef9674324b39832a5c91e286fe8c?version=1.0.1)
> - 资产 2（Skill）：https://agentichub.openjiuwen.com/skills/f1dc8a4f72874ff69934c78c732dc3b0?version=1.0.0
>
> 已严格对齐 `https://agentichub.openjiuwen.com/publish-guide` 与 `openJiuwen-ai/skillhub` 实测规则：
> - **连接器**　v1.0.1 使用 `remote-mcp`，由 `scripts/package_ecosystem_assets.py` 打包。安装包包含远程连接配置与使用指南，不含本地 Python 服务。
> - **`Skill`**：网页上传**本地文件夹**（文件夹名严格与根级 `SKILL.md` 中的 `name` 一致，不要选 `.zip`）+ 上传本地 `assets/icon.png`。

---

## 资产 1：发布 `home-assistant-iot-connector`（连接器 · `.zip`）

- **发布类型**：选择 **`连接器`**（`公开` → `已有连接器的版本更新`）
- **上传连接器包（zip）**：`D:\aaa1031华为比赛\baijiaan-agent\ecosystem_assets\dist\home-assistant-iot-connector-1.0.1.zip`
- **连接器包名**：`home-assistant-iot-connector`
- **版本号**：`1.0.1`
- **显示名**：`Home Assistant IoT Connector`
- **描述**　面向 openJiuwen 的免安装远程物联网 MCP 连接器，提供三层事件路由、设备活性自检与路由统计。
- **标签**：`connector, iot, home-assistant, esp32, remote-mcp`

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
1. 两项资产的公开上架截图已归档至仓库外的 `过程记录/04_生态贡献证明/`，编号 06 为 Skill，编号 08 为 MCP 连接器。
2. 公开链接已收录在 `ecosystem/ecosystem_report.md` 第 2.1 节。
