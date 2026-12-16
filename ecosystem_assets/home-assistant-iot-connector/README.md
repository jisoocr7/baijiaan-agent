# Home Assistant IoT Connector (`home-assistant-iot-connector`)

> **openJiuwen Agentic Hub 免安装远程物联网 MCP 连接器（`remote-mcp` · 一键即用）** | `v1.0.1` | Apache-2.0 License | Team BaiShiKeAn (BaiJiaAn)

## 1. 一键即用说明（Zero-Install Remote MCP）

`v1.0.1` 已全面升级为 **在线 Streamable HTTP 远程 MCP 服务（`remote-mcp`）**：
- **无需本地安装 Python 环境、无需拉取源码、无需解决任何第三方依赖**；
- 安装本连接器后自动指向在线公网 MCP 服务 `http://47.110.151.209:8000/mcp`，在任意 openJiuwen Agent / Studio 中即可一键调用全部 3 个物联网确定性路由工具。

---

## 2. 解决的三大工程痛点（Overview）

将物理世界 IoT 传感器（智能插座、门磁、毫米波雷达、气体/烟雾报警器、ESP32 节点）直接接入大模型 Agent 时，几乎所有项目都会遇到三个典型故障模式：

1. **Token 爆炸**：把高频功耗/在位心跳持续喂给大模型，70%–99% 的 Token 都浪费在正常状态上（本连接器在真实米家智能插座 3 连续 373 次上报中实测省 **99.7%** LLM 调用）。
2. **高危告警延迟与幻觉风险**：把一氧化碳、燃气泄漏、烟雾火灾、一键 SOS 经过 LLM 推理，会带来数秒延迟和不可控风险。
3. **传感器“在线 ≠ 在工作”静默失效**：设备断电离线（`unavailable`）或读数卡死冻结时，若不单独区分 `device_fault` 维保通道，极易误报人员失联惊扰家属。

---

## 3. 内置 MCP 工具（Tools）

| MCP 工具名 | 功能说明 |
|---|---|
| `route_iot_event` | 将标准化的 Home Assistant / ESP32 传感事件经过三层前置路由（Tier-0 `<5ms` 0 Token 高危直达 / Tier-1 规则快路径与离线/冻结自检 / Tier-2 模糊异常移交 openJiuwen Agent） |
| `check_sensor_health` | 记录传感器连续读数并检测“Wi-Fi 在线但数值冻结”或离线故障，独立输出 `device_fault` 维保信号，不误发人员险情 |
| `get_iot_routing_metrics` | 返回累计路由统计与真实节省的大模型调用比例（`llm_saved_pct`） |

---

## 4. 三层确定性路由架构

- **Tier 0 (`urgent_bypass_llm`)**：生命安全类事件（`co_alarm`, `gas_alarm`, `smoke_alarm`, `water_leak`, `sos_button`, `voice_sos`）在 `< 5 ms` 内直接返回紧急联动指令，**0 LLM token**、零模型幻觉。
- **Tier 1 (`rule_fast_path` / `device_fault`)**：离线态（`online=false` / `state="unavailable"`）与连续 3 窗读数冻结独立切入 `device_fault` 维保通道；常规信号（`power`, `door_open`, `presence`, `temperature`, `humidity`）走 **0 LLM token** 规则快路径。
- **Tier 2 (`delegate_to_openjiuwen_agent`)**：仅将真正模糊、多信号交叉或超基线的复合异常移交 `openJiuwen` `ReActAgent` / `Workflow` 深度研判。

---

## 5. 标准接入配置（`mcp.json`）

```json
{
  "mcpServers": {
    "home-assistant-iot-connector": {
      "url": "http://47.110.151.209:8000/mcp"
    }
  }
}
```

完整事件 Schema 与 Home Assistant / ESP32 字段映射示例见 `references/event_schema.md`，Agent 调用指南见 `skills/iot-connector-guide/SKILL.md`。
