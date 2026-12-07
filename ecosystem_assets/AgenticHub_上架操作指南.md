# openJiuwen Agentic Hub 通用资产上架操作指南（3 分钟完成）

> 适用对象：**谢政茹 / 韦昊**（对应复赛评分项「openJiuwen 生态贡献 · 20 分」核心拿分点）。  
> 以下 2 个通用资产包已严格按 `agentichub.openjiuwen.com` 规范封装并打好 `.zip` 成品包（`SKILL.md` 位于根目录、含 512×512 PNG 图标、Apache-2.0 许可、完整示例与全部通过的单元测试）。

---

## 一、已准备好的 2 套直接上传物料

| 资产名称 | 直接上传的 ZIP 成品包 | 上传用 PNG 图标 | 版本号（不带 v） | 资产类型 |
|---|---|---|---|---|
| `confirm-then-escalate-skill` | `ecosystem_assets/dist/confirm-then-escalate-skill-1.0.0.zip` | `ecosystem_assets/confirm-then-escalate-skill/assets/icon.png` | `1.0.0` | **Skill** |
| `home-assistant-iot-connector` | `ecosystem_assets/dist/home-assistant-iot-connector-1.0.0.zip` | `ecosystem_assets/home-assistant-iot-connector/assets/icon.png` | `1.0.0` | **Skill / Connector**（按平台下拉选项选对应项） |

---

## 二、浏览器 4 步上架流程

1. 打开官方市场：https://agentichub.openjiuwen.com 并登录账号；
2. 点击页面右上角 **`+ Publish`（发布）** 按钮，依次发布上面 2 个资产；
3. 按下表直接复制填写元信息：

### 资产 1：`confirm-then-escalate-skill`
- **名称**：`confirm-then-escalate-skill`
- **版本**：`1.0.0`
- **一句话简介**：基于 openJiuwen Workflow 的“先温和确认本人、再分级超时升级”跨行业通用守护技能（支持遇险词直跳最高级、平安回复自动沉淀基线反馈，杜绝误报打扰）。
- **上传文件**：选择 `ecosystem_assets/dist/confirm-then-escalate-skill-1.0.0.zip`
- **上传图标**：选择 `ecosystem_assets/confirm-then-escalate-skill/assets/icon.png`
- **标签**：`workflow`, `escalation`, `human-in-the-loop`, `safety`

### 资产 2：`home-assistant-iot-connector`
- **名称**：`home-assistant-iot-connector`
- **版本**：`1.0.0`
- **一句话简介**：面向 openJiuwen 的 Home Assistant / ESP32 通用物联网接入连接器，内置高危事件 0 token 毫秒级绕过大模型直达、日常传感规则快路径（实测省 80%+ token）与传感器“在线≠在工作”假在线自检。
- **上传文件**：选择 `ecosystem_assets/dist/home-assistant-iot-connector-1.0.0.zip`
- **上传图标**：选择 `ecosystem_assets/home-assistant-iot-connector/assets/icon.png`
- **标签**：`connector`, `iot`, `home-assistant`, `esp32`, `edge-ai`

4. **留存复赛评分证据（非常关键！）**：
   - 提交审核后及审核通过上架后，分别截取高清页面图存入 `D:\aaa1031华为比赛\过程记录\04_生态贡献证明\`；
   - 复制 2 个资产的**公开访问链接**，在无痕浏览器确认免登录可打开，然后填入复赛提交文档 `ecosystem/ecosystem_report.md` 的 `2.1 贡献的生态资产` 章节！
