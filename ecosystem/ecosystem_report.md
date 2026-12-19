# 生态使用与贡献说明

> **参赛团队**：百事可安队（作品：《百家安 —— 做老百姓的 Agent》，设备互联赛道；团队成员：韦昊、杨海英、谢政茹）  
> **团队社区贡献账号**：GitHub / openJiuwen Agentic Hub **`@jisoocr7`**（队长 韦昊；下文所有 Agentic Hub 生态资产与 `openJiuwen-ai/agent-core` Issue 均由本队该账号发布，包内 `LICENSE` / `README.md` / `manifest.json` 均署名 `Team BaiShiKeAn (BaiJiaAn)`）  
> **运行环境**　Python 3.12，`openjiuwen==0.1.21`

---

## 一、生态使用情况

### 1.1 使用的 openJiuwen 框架能力
百家安用 openJiuwen 控制晨间守护的状态转换，并调用专业智能体理解和生成自然语言。紧急事件由本地规则直接触发 L4 告警，普通设备上报由连接器处理。

| 框架能力 | 业务作用 | 源码位置 |
|---|---|---|
| Workflow、Start、End、WorkflowComponent | 证据检查、本人确认、分级决策。工作流返回状态、级别、撤警标记、通知标记与等待秒数 | `src/baijiaan/agents/escalation_workflow.py` |
| create_workflow_session | 为每次状态转换创建独立会话。应用层用 SQLite 持久化未结束的真实告警与下一截止时间 | `src/baijiaan/hub/morning.py`、`src/baijiaan/memory/store.py` |
| AgentCard、ReActAgentConfig、ReActAgent.invoke | 研判、方言问候、回复解析、反诈和周报五项任务。研判结果进入问候生成，回复分类可否决不确定的撤警 | `src/baijiaan/agents/guardian_agents.py` |
| ToolCard、LocalFunction、ability_manager.add_ability | 六个只读工具，分别查询当前家庭的偏好、设备、活动、基线、设备健康和告警时间线 | `src/baijiaan/agents/evidence.py` |
| 团队守护 Skill | 主工程继承同一份异常检查、本人确认和分级计划节点，按实际到期事件执行计划 | `ecosystem_assets/confirm-then-escalate-skill/scripts/escalation_engine.py` |
| 团队 MCP 连接器 | 主工程与公开 `/mcp` 服务复用 RemoteIoTRouter，各家庭及演示使用独立采样历史。Agent 读取已有健康结论，避免重复采样 | `src/baijiaan/api/mcp_endpoint.py` |

### 1.2 接入方式及调用链路

1. **设备事件**　`POST /api/v1/events` 接收带时间戳的插座、门磁和雷达事件。显式离线、冻结及缺少新鲜插座读数进入设备检查。近期有效用电或开门可终止普通晨间等待。毫米波仅作辅助。
2. **个人基线**　北京时间 04:00 至 12:00 记录真实硬件首个有效用电或开门时刻。取前 14 天内最近至多 7 个有效日，满 3 日后用中位数修正档案基线，偏移限制为前后 30 分钟。单次语音反馈只作记忆。
3. **晨间检查**　混合模式下，基线后 20 分钟起的新鲜真机功率上报可触发每日检查。也可提交 `morning_check`。Workflow 通过 `gate → confirm → dispatch` 产生结构化决策，事件中枢负责执行、计时与广播。
4. **Agent 协作**　需要问候时，预取六项授权范围内的证据，研判 Agent 可主动查询工具。工具不接收家庭 ID。方言 Agent 根据研判生成问候。本人明确求救直接走紧急通道，无需模型确认。普通回复须通过规则与分类双重检查，含糊回复保留原截止时间。
5. **分级执行**　L1 等待 5 分钟，L2 电话确认阶段等待 3 分钟，L3 家属通知后等待 15 分钟，再进入 L4 社区协助。混合模式在 L3 前复核功率数据新鲜度，断流时转入设备检查。电话外呼和社区派单为模拟环节。飞书发送结果由 `feishu_notified` 单独表示。预设场景快进时间，不计入真机作息样本。

### 1.3 使用生态能力前后的效果或效率变化

| 验证对象 | 对照与方法 | 结果 |
|---|---|---|
| 晨间模拟回复 | 固定 10 条合成回复，含 3 条报平安、3 条含糊回复和 4 条求助。对照旧版非空回复直接撤警的条件 | 旧条件误撤 7 条。另用 qwen-plus 单次提示批量分类，8/10 符合预期，误撤 0 条。Workflow 为 10/10，误撤 0 条。结果仅适用于这组样本 |
| 业务链路 | 19 项隔离回归，覆盖超时、重复事件、冷启动恢复、设备故障、跨家庭隔离、模型超时与紧急抢占 | 19 项通过。独立 Skill 的 5 项用例另行通过 |
| 模型工具调用 | 合成输入，真实 qwen-plus。预取与模型主动调用分开记录 | 一次运行中模型主动调用 `check_sensor_health` 和 `get_personal_baseline`，研判 2854 ms，问候 998 ms |
| 紧急分流 | 100 次本地演示事件，计时从进入事件中枢至返回，未接入设备网络、持久化和外部通知 | 100 次均绕过模型，P50 0.0297 ms，P95 0.0994 ms。该值仅表示本地演示路径耗时 |
| 日常路由 | 2026-12-16 插座联调记录，373 条上报 | 历史 `llm_saved_pct` 为 99.7%，表示无需模型的事件占比，不等于实际账单降幅 |

在源码仓库根目录运行以下命令。前两项不调用外部模型，最后一项需配置模型服务，使用合成输入且不发送飞书。

```bash
uv run --frozen python tests/test_guard_integration.py
uv run --frozen python scripts/verify_ecosystem.py
uv run --frozen python scripts/verify_ecosystem.py --live
```

---

### 1.4 工作流与工具调用验收

2026 年 12 月 19 日，`b1e5ddb` 连续两轮通过公网验收。两种晨间场景共执行四次，轨迹均包含 `check_sensor_health` 和 `get_personal_baseline`。明确报平安后撤警，持续无应答时进入 L3。每轮同时验证了 MCP 的事件路由、设备健康与路由统计工具。

固定集的 180 条合成输入在离线和接入千问时均命中预期分支。千问路径实际调用模型 80 次，其他分支可由规则与护栏处理。另一次 500 条紧急事件复测引入临时 SQLite 和本地推送回调，测量边界不同于上表的 100 次纯路由测试。详见[公开实测记录](https://github.com/jisoocr7/baijiaan-agent/blob/main/docs/validation.md)。

## 二、生态贡献情况

### 2.1 贡献的生态资产

团队将分级守护流程和物联网事件路由封装为两项可独立复用的资产，均已在 **openJiuwen Agentic Hub** 公开上架，采用 Apache-2.0 许可。

| # | 资产名称 | 类型 | 版本 | 公开访问链接 & 资产 ID | 解决的通用痛点 | 状态 |
|---|---|---|---|---|---|---|
| 1 | **`先确认后分级升级守护 Skill`** (`confirm-then-escalate-skill`) | **Skill (`skill`)** | `1.0.0` | https://agentichub.openjiuwen.com/skills/f1dc8a4f72874ff69934c78c732dc3b0?version=1.0.0 <br>(`plugin_id: f1dc8a4f72874ff69934c78c732dc3b0`) | 基于 `openJiuwen Workflow` 封装“先温和确认本人 → 平安回复自动撤警并沉淀基线反馈 / 遇险词直跳最高级 / 超时按 L1→L4 逐级通知”的跨行业守护技能，适用于独居守护、单人作业巡检、慢病随访与运维值班告警，杜绝误报疲劳。 | **✅ 已正式上架公开市场**（2026/12/10 审核通过，公开页可检索下载，已有 3 次真实下载） |
| 2 | **Home Assistant IoT Connector** (`home-assistant-iot-connector`) | 连接器 (`agent-mcp` / `remote-mcp`) | `1.0.1` | [Home Assistant IoT Connector v1.0.1](https://agentichub.openjiuwen.com/assets/d263ef9674324b39832a5c91e286fe8c?version=1.0.1) <br>`asset_id: d263ef9674324b39832a5c91e286fe8c` | 通过 Streamable HTTP 提供事件分流、传感器离线与冻结检测、路由指标查询。客户端无需本地部署 MCP 服务。 | **✅ 已正式上架公开市场**（截至 2026-12-19，官网显示 2 次下载） |

两项资产均由团队账号 **`jisoocr7`** 发布，署名 `Team BaiShiKeAn (BaiJiaAn)`。源码及测试位于 `ecosystem_assets/`，打包脚本为 `scripts/package_ecosystem_assets.py`。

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

也可运行本地协议与路由测试：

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
        subject_reply="我今天起晚了，好着呢",
    )
    decision = await run_confirm_then_escalate(req, session_id="demo-001")
    print(decision["status"], decision["notified_tiers"])
    # 输出: RESOLVED_BY_SUBJECT [1]

asyncio.run(demo())
```
