# Home Assistant IoT Connector (`home-assistant-iot-connector`)

> **openJiuwen Agentic Hub 通用物联网 MCP 连接器** | Apache-2.0 License | Team BaiShiKeAn (BaiJiaAn)

## 1. 解决的三大工程痛点（Overview）

将物理世界 IoT 传感器（智能插座、门磁、毫米波雷达、气体/烟雾报警器、ESP32 节点）直接接入大模型 Agent 时，几乎所有项目都会遇到三个典型故障模式：

1. **Token 爆炸**：把 5 秒一次的常规功耗/在位心跳持续喂给大模型，70%–95% 的 Token 都浪费在正常状态上。
2. **高危告警延迟与幻觉风险**：把一氧化碳、燃气泄漏、烟雾火灾、一键 SOS 经过 LLM 推理，会带来数秒延迟和不可控的非确定性风险。
3. **传感器“在线 ≠ 在工作”静默失效**：雷达或环境传感器保持 Wi-Fi 在线，但读数已卡死不变，若不单独区分“设备故障”与“人员异常”，要么静默漏报、要么误报警扰民。

`home-assistant-iot-connector` 以轻量、跨行业的标准 `stdio-mcp` 连接器形态运行在任意 `openJiuwen` Agent / Workflow 之前，一次性解决上述三类问题。

---

## 2. 内置 MCP 工具（Tools）

| MCP 工具名 | 功能说明 |
|---|---|
| `route_iot_event` | 将标准化的 Home Assistant / ESP32 传感事件经过三层前置路由（Tier-0 高危 0 token 毫秒直达 / Tier-1 日常规则快路径 / Tier-2 复杂异常移交 openJiuwen Agent） |
| `check_sensor_health` | 记录传感器连续读数并检测“Wi-Fi 在线但数值冻结”故障，独立输出 `device_fault` 维保信号，不误发人员险情 |
| `get_iot_routing_metrics` | 返回累计路由统计与真实节省的大模型调用比例（`llm_saved_pct`） |

---

## 3. 三层确定性路由架构

- **Tier 0 (`urgent_bypass_llm`)**：生命安全类事件（`co_alarm`, `gas_alarm`, `smoke_alarm`, `water_leak`, `sos_button`）在 `< 5 ms` 内直接返回紧急联动指令，**0 LLM token**、零模型幻觉。
- **Tier 1 (`rule_fast_path` / `device_fault`)**：常规信号（`power`, `door_open`, `presence`, `environment`）先过 `FrozenSensorSelfCheck` 与正常区间规则，**0 LLM token**；若连续 `N` 次读数冻结，单独发出 `device_fault` 设备报修信号。
- **Tier 2 (`delegate_to_openjiuwen_agent`)**：仅将真正模糊、多信号交叉或超基线的复合异常交给 `openJiuwen` `ReActAgent` / `Workflow` 进行深度研判与分级响应。

---

## 4. 安全边界与规范

- **零侵入上游源码**：仅通过 Home Assistant 官方 REST API (`/api/states/{entity_id}`) 或标准 HTTP JSON 上报对接，不复制任何上游核心代码。
- **零硬编码凭据**：`HA_ACCESS_TOKEN` 严格通过环境变量 / `token-schema.json` 占位符注入。
- **安全测试**：CO / 燃气告警仅使用物理测试按钮或仿真事件验证，严禁室内释放真实有害气体。

---

## 5. 本地快速验证

```bash
python scripts/demo_cli.py
python tests/test_iot_connector.py
```

完整事件 Schema 与 Home Assistant / ESP32 映射示例见 `references/event_schema.md`。
