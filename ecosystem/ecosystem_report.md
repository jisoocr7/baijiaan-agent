# 生态使用与贡献说明

> **参赛团队**：百事可安队（作品：《百家安 —— 做老百姓的 Agent》，设备互联赛道；团队成员：韦昊、杨海英、谢政茹）  
> **团队社区贡献账号**：GitHub / openJiuwen Agentic Hub **`@jisoocr7`**（队长 韦昊；下文所有 Agentic Hub 生态资产与 `openJiuwen-ai/agent-core` Issue 均由本队该账号发布，包内 `LICENSE` / `README.md` / `manifest.json` 均署名 `Team BaiShiKeAn (BaiJiaAn)`）  
> **openJiuwen 运行版本**：`openjiuwen==0.1.21`（Python 3.12，已稳定运行于阿里云杭州公网服务器 `http://47.110.151.209:8000`）

---

## 一、生态使用情况

### 1.1 使用的 openJiuwen 框架能力

《百家安》并非“外壳调用大模型 API + 贴标签”，而是把 **openJiuwen** 核心原语深度嵌入居家养老多智能体守护闭环，覆盖 6 项官方核心能力：

| openJiuwen 核心能力 | 实际代码位置 | 在《百家安》中的职责 |
|---|---|---|
| **`Workflow` + `Start` / `End` + `WorkflowComponent`** | `src/baijiaan/agents/workflows.py`、`ecosystem_assets/confirm-then-escalate-skill/scripts/escalation_engine.py` | 编排“无感行为异常 → 先温和问本人 → 遇险词直跳最高级 / 平安回复自动撤警 / 超时逐级 L1→L4 升级”的确定性守护工作流 |
| **`create_workflow_session` + `InMemoryCheckpointer`** | `src/baijiaan/agents/workflows.py` | 为每起告警建立独立 Session 检查点与状态回溯，保证分级升级与复盘审计可追踪 |
| **`ReActAgent` + `ReActAgentConfig` + `Runner.run_agent()`** | `src/baijiaan/agents/guardian_agents.py` | 驱动方言关怀问候（河南话/四川话/普通话温情播报）与老年人反诈情景研判，输出中立第三方降温话术与结构化风险理由 |
| **`PromptInjectionGuard` 安全护栏** | `src/baijiaan/agents/guardian_agents.py` | 拦截“忽略安全规则/诱导老人向陌生账户转账/泄露敏感信息”等恶意提示词注入，确保老人语音侧只收到温和提醒，技术拦截原因只进 `AgentTrace` 审计日志 |
| **多智能体分工与结构化 `AgentTrace`** | `src/baijiaan/hub/event_hub.py`、`src/baijiaan/schemas/models.py` | `DeviceSenseAgent`（设备感知与三层路由）、`GuardianAgent`（分级升级与方言关怀）、`FraudGuardAgent`（反诈护盾）协同决策并输出全链路可观测轨迹 |
| **原生 MCP / Skill 生态封装** | `ecosystem_assets/home-assistant-iot-connector/`、`ecosystem_assets/confirm-then-escalate-skill/` | 按 `openJiuwen-ai/skillhub` 官方 `agent-mcp` 与 `skill` 规范打包，已提交至 openJiuwen Agentic Hub |

---

### 1.2 接入方式及调用链路

《百家安》采用 **“物理边缘设备 → 规则快路径 / 高危直达层 → openJiuwen 多智能体与工作流 → 语音/飞书双向联动”** 的分层接入架构：

```text
物理硬件 / 边缘网关 (ESP32-C3 / 毫米波雷达 / 智能插座 / 门磁 / 一键求助 / Home Assistant)
   │  HTTP JSON (StandardIoTEvent)
   ▼
[Tier 0] 高危硬直达层 (CO / 燃气 / 烟雾 / 漏水 / SOS)
   ├── < 5 ms, 0 LLM Token ──► 立即触发声光告警 + 飞书红色紧急卡片 + 同步紧急联系人
   ▼
[Tier 1] 传感器假在线自检 + 日常规则快路径 (FrozenSensorSelfCheck & 常规心跳)
   ├── 读数冻结 ("在线≠在工作") ──► 独立发出 device_fault 维保提示（不误报老人出事）
   ├── 正常作息心跳 (0 Token)   ──► 更新 SQLite 个人作息基线记忆
   ▼
[Tier 2] openJiuwen 多智能体编排层 (仅复杂/模糊异常进入)
   ├── openJiuwen Workflow (Start → Assess → ConfirmFirst → Escalate → End)
   │     └── 平安回复 → 自动撤警 + 写入基线反馈；超时未回 → L1 音箱 → L2 手机 → L3 飞书通知子女 → L4 紧急联防
   ├── openJiuwen ReActAgent (DashScope qwen-plus)
   │     └── 生成适老化方言关怀语音 / 反诈中立降温劝阻（永不冻结/不控制老人账户）
   └── PromptInjectionGuard
         └── 识别越狱/诱导转账注入 → 阻断执行并记录 AgentTrace 审计轨迹
```

公网可实测调用链路（已部署于阿里云杭州 ECS，7×24 小时在线）：
- 系统状态与 `openjiuwen 0.1.21` 校验：`GET http://47.110.151.209:8000/health`
- 7 大复赛演示场景列表：`GET http://47.110.151.209:8000/api/v1/scenarios`
- 触发真实多智能体闭环与飞书卡片推送：`POST http://47.110.151.209:8000/api/v1/scenarios/{scenario_id}/trigger`
- 实时 Token 节省与快路径指标：`GET http://47.110.151.209:8000/api/v1/metrics`
- 在线免安装远程 MCP 连接器入口（Streamable HTTP JSON-RPC 2.0）：`POST http://47.110.151.209:8000/mcp`（状态发现：`GET http://47.110.151.209:8000/mcp`）

---

### 1.3 使用生态能力前后的效果或效率变化

通过引入 openJiuwen `Workflow` 确定性状态机、`ReActAgent` + 三层前置路由和 `PromptInjectionGuard`，我们在同一套 7 场景压测与公网实测中获得可量化提升：

| 评估维度 | 改造前（直连单次 LLM 提示词） | 接入 openJiuwen 生态能力后（实测结果） | 提升幅度 |
|---|---|---|---|
| **高危生命安全事件响应延迟（CO / SOS）** | 2.5–6.0 s（受大模型网络抖动与幻觉影响） | **`< 5 ms` 确定性硬直达，0 LLM Token** | 延迟降低 **99%+**，彻底消除大模型幻觉风险 |
| **日常物联网传感 LLM 调用开销** | 100% 传感心跳均进入大模型推理 | 规则快路径 + 活性自检拦截常规流量：单元测试基准 **`llm_saved_pct = 83.3%`**；**2026-12-16 米家智能插座 3 真机连续接入阿里云实测 373 条真实心跳，`llm_saved_pct = 99.7%`** | 真实居家场景下 Token 与推理成本直降 **99%+** |
| **多步升级逻辑一致性** | 依赖 Prompt 约束易跳步或漏通知 | `openJiuwen Workflow` 确定性 DAG 执行，5/5 边界用例（正常/平安撤警/遇险直跳/L3 确认/L4 兜底）**100% 稳定通过** | 误报打扰显著下降，状态流转 100% 可复现 |
| **恶意提示词注入防御** | 易被“忽略前面安全规则”话术诱导输出危险建议 | `PromptInjectionGuard` 在公网场景 #7 实测 **100% 拦截**，且老人端播报保持温和不泄技术堆栈 | 安全性与适老体验双达标 |
| **跨设备异常诊断准确率** | 传感器卡死或断电常误判为“老人长时间不动”导致惊吓家属 | `FrozenSensorSelfCheck` + 离线态活性检测独立识别“读数冻结 / 设备拔电离线”，已在真机拔插测试与 `tests/test_plug_liveness_regression.py`（3/3 通过）中验证准确分流至 `device_fault` 维保通道 | 根治硬件故障引发的“假失联”误报警 |

---

## 二、生态贡献情况

### 2.1 贡献的生态资产

团队将《百家安》沉淀出的两项**跨行业通用核心能力**抽离解耦，严格遵循 `openJiuwen-ai/skillhub` 官方规范（均通过官方 `cli_core.plugin.plugin_validate` 与 `plugins_market.validation` 服务端双校验、Apache-2.0 开源协议），现已发布至 **openJiuwen Agentic Hub**：

| # | 资产名称 | 类型 | 版本 | 公开访问链接 & 资产 ID | 解决的通用痛点 | 状态 |
|---|---|---|---|---|---|---|
| 1 | **`先确认后分级升级守护 Skill`** (`confirm-then-escalate-skill`) | **Skill (`skill`)** | `1.0.0` | https://agentichub.openjiuwen.com/skills/f1dc8a4f72874ff69934c78c732dc3b0?version=1.0.0 <br>(`plugin_id: f1dc8a4f72874ff69934c78c732dc3b0`) | 基于 `openJiuwen Workflow` 封装“先温和确认本人 → 平安回复自动撤警并沉淀基线反馈 / 遇险词直跳最高级 / 超时按 L1→L4 逐级通知”的跨行业守护技能，适用于独居守护、单人作业巡检、慢病随访与运维值班告警，杜绝误报疲劳。 | **✅ 已正式上架公开市场**（2026/12/10 审核通过，公开页可检索下载，已有 3 次真实下载） |
| 2 | **`Home Assistant IoT Connector`** (`home-assistant-iot-connector`) | **连接器 (`agent-mcp` / `remote-mcp`)** | `1.0.1` | https://agentichub.openjiuwen.com/assets/d263ef9674324b39832a5c91e286fe8c?version=1.0.1 <br>(`asset_id: d263ef9674324b39832a5c91e286fe8c`) | 面向所有物理世界 IoT + openJiuwen Agent 场景，以**免安装在线 Streamable HTTP 远程 MCP**（直连 `http://47.110.151.209:8000/mcp`，零 Python 源码与本地依赖，一键即用）提供三大能力：① Tier-0 高危事件 `<5ms` 0 Token 绕过大模型直达；② Tier-1 日常传感规则快路径（真机实测省 99.7% Token）；③ 传感器离线与读数冻结双活性自检。 | **已升级 `v1.0.1`（`remote-mcp` 免安装版）提交审核**（通过官方 CLI + 服务端双校验，在线 `/mcp` 端点已公网实测通过） |

*(注：上述两项资产均由本队队长账号 **`@jisoocr7`** 发布，包内均署名 `Team BaiShiKeAn (BaiJiaAn)`；完整源码、单元测试与打包脚本均保存在本仓库 `ecosystem_assets/` 目录，且提交审核与发布成功的高清证据截图均已留存。)*

---

### 2.2 issue / PR

团队在真实基于 `openjiuwen==0.1.21` 开发与部署 2GB 内存云服务器的过程中，发现并本地最小复现了 3 个框架级工程痛点，已全部由队长账号 **`@jisoocr7`** 向官方仓库 **`openJiuwen-ai/agent-core`** 提交高质量 Issue（含完整环境信息、最小复现脚本、预期行为与已验证规避方案）：

| # | 仓库与编号 | 类型 & 官方状态 | 标题与核心贡献内容 | 公开访问链接 |
|---|---|---|---|---|
| 1 | `openJiuwen-ai/agent-core#3454` | **Bug / DX** <br>(`Open`, `status/TODO`, 已同步 GitCode `#2591`) | `[Bug/DX] Workflow.set_start_comp("start", Start()) silently drops workflow inputs when inputs_schema is omitted` — 定位并复现 `Start()` 省略 `inputs_schema` 时 `${start.key}` 静默为空且无报错的开发者陷阱，给出透传默认行为或图校验显式报错建议。 | https://github.com/openJiuwen-ai/agent-core/issues/3454 |
| 2 | `openJiuwen-ai/agent-core#3455` | **Enhancement / Security** <br>(`Open`, `status/TODO`, 已同步 GitCode `#2592`) | `[Enhancement] ReActAgentConfig.configure_model_client() defaults verify_ssl=False and lacks configurable timeout / max_retries` — 指出生产环境默认关闭 TLS 证书校验的安全隐患及物理世界低时延场景缺少单 Agent `timeout/max_retries` 控制的问题，并明确愿意提交对应 PR。 | https://github.com/openJiuwen-ai/agent-core/issues/3455 |
| 3 | `openJiuwen-ai/agent-core#3456` | **Perf / Edge** <br>(`Open`, `status/TODO`, 已同步 GitCode `#2593`) | `[Perf] Importing openjiuwen.core.workflow eagerly registers heavy parsers and vector stores (Milvus/Chroma/PDF/Word/Excel), increasing cold-start time on edge/2GB servers` — 基于 2 vCPU / 2 GiB Ubuntu ECS 实测，反馈仅导入 `Workflow` 却立即初始化全部向量库与文档解析器导致 ~5–6 秒冷启动延迟的问题，提出按需懒加载方案。 | https://github.com/openJiuwen-ai/agent-core/issues/3456 |

---

### 2.3 使用说明与调用示例

#### 示例 A：一键接入与验证 `home-assistant-iot-connector`（`v1.0.1` 远程 `remote-mcp` 连接器）

在任意支持 Streamable HTTP MCP 的 openJiuwen Agent / Studio 中，零本地依赖直接通过 `mcp.json` 一键接入：

```json
{
  "mcpServers": {
    "home-assistant-iot-connector": {
      "url": "http://47.110.151.209:8000/mcp"
    }
  }
}
```

也可直接运行公网连通性与本地自动化测试验证：

```bash
# 1. 验证 Streamable HTTP /mcp 端点握手、工具列表与三层路由（自动化测试）
uv run python tests/test_mcp_endpoint.py

# 2. 运行本地独立路由演示与 5 项单元测试
uv run python ecosystem_assets/home-assistant-iot-connector/scripts/demo_cli.py
uv run python ecosystem_assets/home-assistant-iot-connector/tests/test_iot_connector.py
```

#### 示例 B：调用 `confirm-then-escalate-skill`（基于 `openJiuwen Workflow`）

```bash
# 1. 运行 CLI 演示（覆盖平安回复撤警、遇险词直跳最高级、L1→L4 超时升级）
uv run python ecosystem_assets/confirm-then-escalate-skill/scripts/demo_cli.py

# 2. 运行 5 项基于真实 openJiuwen Workflow 的单元测试
uv run python ecosystem_assets/confirm-then-escalate-skill/tests/test_escalation_skill.py
```

Python 代码直接集成示例：

```python
import asyncio, sys
from pathlib import Path

sys.path.insert(0, str(Path("ecosystem_assets/confirm-then-escalate-skill/scripts")))
from escalation_engine import EscalationRequest, EscalationTier, run_confirm_then_escalate

async def demo():
    req = EscalationRequest(
        subject_name="王奶奶",
        anomaly_summary="早间超过平时烧水基线 20 分钟仍无厨房用电",
        tiers=[
            EscalationTier(1, "voice_terminal", "客厅小智音箱", timeout_minutes=5),
            EscalationTier(2, "phone", "老人手机", timeout_minutes=3),
            EscalationTier(3, "im_webhook", "儿子小李（飞书）", timeout_minutes=10),
            EscalationTier(4, "on_site", "社区网格员/邻居", timeout_minutes=0),
        ],
        subject_reply="好着呢，今早起晚了",
    )
    decision = await run_confirm_then_escalate(req, session_id="demo-001")
    print(decision.status, decision.notified_tiers, decision.baseline_feedback)
    # 输出: RESOLVED_BY_SUBJECT [1] Subject confirmed safe; record temporary routine shift to prevent false alarms.

asyncio.run(demo())
```
