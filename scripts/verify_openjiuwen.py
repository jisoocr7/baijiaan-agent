"""Minimal verification script for openJiuwen 0.1.21 + BaiJiaAn skeleton.

Usage:
    uv run python scripts/verify_openjiuwen.py
"""
from __future__ import annotations

import asyncio
import json
import sys

import openjiuwen
from openjiuwen.core.single_agent import AgentCard, ReActAgent, ReActAgentConfig
from openjiuwen.core.workflow import WorkflowExecutionState, create_workflow_session

from baijiaan.agents.escalation_workflow import build_morning_guard_workflow
from baijiaan.config import get_settings
from baijiaan.schemas.events import StandardEvent


async def run_workflow_checks() -> None:
    print(f"[1/3] Python: {sys.version.split()[0]} | openjiuwen: {openjiuwen.__version__}")

    # Verify unified event schema
    sample_event = StandardEvent(
        user_id="elder_001",
        source="ha.smart_plug",
        type="morning_check",
        payload={"device": "kettle_plug", "power_w": 0.0, "baseline_time": "06:50"},
    )
    print(f"      StandardEvent OK -> {sample_event.source}/{sample_event.type} ({sample_event.event_id[:8]})")

    wf = build_morning_guard_workflow()

    # Case A: Elder replies "我起晚了，好着呢" -> resolved at level 1 without disturbing child
    res_a = await wf.invoke(
        inputs={
            "elder_name": "王奶奶",
            "baseline_kettle_time": "06:50",
            "check_time": "07:10",
            "kettle_active": False,
            "door_opened": False,
            "phone_steps": 0,
            "simulated_voice_reply": "我今天起晚了，好着呢",
            "simulated_phone_answered": False,
            "simulated_child_confirmed": False,
        },
        session=create_workflow_session(session_id="verify-case-a"),
    )
    assert res_a.state == WorkflowExecutionState.COMPLETED, f"Case A failed: {res_a}"
    print("\n[2/3] openJiuwen Workflow Case A (本人回应，解除告警):")
    print(json.dumps(res_a.result, ensure_ascii=False, indent=2))

    # Case B: No reply & no answer -> escalates through all 4 tiers (07:10 -> 07:15 -> 07:18 -> 07:33)
    res_b = await wf.invoke(
        inputs={
            "elder_name": "王奶奶",
            "baseline_kettle_time": "06:50",
            "check_time": "07:10",
            "kettle_active": False,
            "door_opened": False,
            "phone_steps": 0,
            "simulated_voice_reply": "",
            "simulated_phone_answered": False,
            "simulated_child_confirmed": False,
        },
        session=create_workflow_session(session_id="verify-case-b"),
    )
    assert res_b.state == WorkflowExecutionState.COMPLETED, f"Case B failed: {res_b}"
    print("\n      openJiuwen Workflow Case B (未回应，逐级自动升级):")
    print(json.dumps(res_b.result, ensure_ascii=False, indent=2))


async def run_optional_llm_check() -> None:
    settings = get_settings()
    if not settings.has_real_llm_key:
        print(
            "\n[3/3] ReActAgent 真实大模型联调：跳过（当前未配置 .env 中的 LLM_API_KEY）。"
            "\n      如需验证真实 LLM，复制 .env.example 为 .env 并填入 API Key 后重新运行本脚本即可。"
        )
        return

    print(f"\n[3/3] 检测到真实 LLM_API_KEY，正在验证 ReActAgent ({settings.llm_provider}/{settings.llm_model_name})...")
    card = AgentCard(
        id="baijiaan_verify_agent",
        name="baijiaan_empathy_speaker",
        description="百家安适老化中立第三方沟通话术验证 Agent",
    )
    config = (
        ReActAgentConfig()
        .configure_model_client(
            provider=settings.llm_provider,
            api_key=settings.llm_api_key,
            api_base=settings.llm_api_base,
            model_name=settings.llm_model_name,
        )
        .configure_max_iterations(2)
    )
    agent = ReActAgent(card=card).configure(config)
    resp = await agent.invoke(
        {"query": "请用温和、体面的一句话向独居的王奶奶问早安（25字以内，不要像说教）。"}
    )
    print("      ReActAgent 响应:", resp)


async def main() -> None:
    await run_workflow_checks()
    await run_optional_llm_check()
    print("\n✅ openJiuwen 最小环境验证全部通过！")


if __name__ == "__main__":
    asyncio.run(main())
