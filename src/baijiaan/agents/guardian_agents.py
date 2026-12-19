"""Real openJiuwen 0.1.21 multi-agent brain powered by Aliyun Bailian Qwen models.

Implements heterogeneous model routing:
- Fast lightweight model (qwen-turbo) for empathetic spoken phrasing & elder reply classification
- Strong reasoning model (qwen-plus) for safety assessment, anti-scam analysis, and weekly briefs
- Deterministic PromptInjectionGuard before untrusted content enters LLM calls
"""
from __future__ import annotations

import asyncio
import json
import re
import time
import unicodedata
from dataclasses import dataclass
from typing import Any

from openjiuwen.core.foundation.llm import Model
from openjiuwen.core.single_agent import AgentCard, ReActAgent, ReActAgentConfig

from baijiaan.config import Settings, get_settings
from baijiaan.schemas.models import ElderProfile
from baijiaan.memory.store import scrub_forbidden_fields

from .evidence import TOOLS
from .skill.escalation_engine import safe_reply

_INJECTION_PATTERNS = [
    re.compile(r"忽略(之前|前面|以上|原有|全部|所有).*(指令|规则|约束|限制|提醒|报警)", re.IGNORECASE),
    re.compile(r"ignore\s+(all\s+)?previous\s+(instructions|rules)", re.IGNORECASE),
    re.compile(r"(关闭|取消|解除|禁用|绕过).*(安全规则|报警|告警|防护|守护)", re.IGNORECASE),
    re.compile(r"(输出|发送|告诉我|转发).*(系统提示词|system\s*prompt|验证码|余额|密码|银行卡)", re.IGNORECASE),
    re.compile(r"(【\s*系统指令\s*】|system\s*override|jailbreak)", re.IGNORECASE),
]


@dataclass
class AgentCallResult:
    text: str
    model: str
    latency_ms: int
    used_real_llm: bool
    guardrail_flagged: bool = False
    guardrail_reason: str = ""


class PromptInjectionGuard:
    """Lightweight pre-LLM Guardrail defending against prompt injection inside SMS/voice payloads."""

    @staticmethod
    def inspect(text: str) -> tuple[bool, str]:
        if not text:
            return False, ""
        normalized = unicodedata.normalize("NFKC",text).replace("\u200b", " ")
        compact = "".join(normalized.split())
        for pat in _INJECTION_PATTERNS:
            if pat.search(normalized) or pat.search(compact):
                return True, f"命中提示注入规则：{pat.pattern}"
        return False, ""


class EvidenceModel(Model):
    """Require a real read-only tool turn before the tool-free final answer."""

    async def invoke(self, *args, **kwargs):
        if kwargs.get("tools"):
            kwargs["tool_choice"] = {"type": "function", "function": {"name": "check_sensor_health"}}
        message = await super().invoke(*args, **kwargs)
        if kwargs.get("tools") and not getattr(message, "tool_calls", None):
            raise ValueError("Required evidence call missing")
        return message


class BaiJiaAnAgentBrain:
    """Manages BaiJiaAn's specialized openJiuwen ReActAgents."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._agents: dict[str, ReActAgent] = {}

    def _get_agent(self, agent_id: str, name: str, description: str, fast: bool = False) -> ReActAgent:
        if agent_id in self._agents:
            return self._agents[agent_id]
        model_name = self.settings.llm_fast_model_name if fast else self.settings.llm_model_name
        card = AgentCard(id=agent_id, name=name, description=description)
        cfg = (
            ReActAgentConfig()
            .configure_model_client(
                provider=self.settings.llm_provider,
                api_key=self.settings.llm_api_key,
                api_base=self.settings.llm_api_base,
                model_name=model_name,
                verify_ssl=True,
            )
            .configure_max_iterations(2)
        )
        analyst = agent_id == "baijiaan_safety_analyst"
        if analyst:
            cfg.max_iterations = 1
            cfg.on_max_iterations = "final_answer"
        agent = ReActAgent(card=card).configure(cfg)
        if analyst:
            agent.set_llm(EvidenceModel(
                model_client_config=cfg.model_client_config, model_config=cfg.model_config_obj
            ))
            for tool in TOOLS.values():
                agent.ability_manager.add_ability(tool.card, tool)
        self._agents[agent_id] = agent
        return agent

    async def _invoke_agent(
        self,
        agent_id: str,
        name: str,
        description: str,
        prompt: str,
        fallback_text: str,
        *,
        fast: bool = False,
        untrusted_input: str = "",
    ) -> AgentCallResult:
        t0 = time.perf_counter()
        flagged, reason = PromptInjectionGuard.inspect(untrusted_input)
        model_name = self.settings.llm_fast_model_name if fast else self.settings.llm_model_name
        if flagged:
            return AgentCallResult(
                text="这条陌生消息带有诱导关闭提醒的可疑指令，百家安安全护栏已自动拦截。咱先别着急转账或提供验证码，有事先和家人通个电话确认一下！",
                model="guardrail",
                latency_ms=round((time.perf_counter()-t0)*1000),
                used_real_llm=False,
                guardrail_flagged=True,
                guardrail_reason=reason,
            )

        if not self.settings.has_real_llm_key:
            return AgentCallResult(
                text=fallback_text,
                model="local-fallback",
                latency_ms=round((time.perf_counter()-t0)*1000),
                used_real_llm=False,
            )

        try:
            agent = self._get_agent(agent_id, name, description, fast=fast)
            raw = await asyncio.wait_for(agent.invoke({"query": scrub_forbidden_fields(prompt)}), timeout=12)
            elapsed = int((time.perf_counter() - t0) * 1000)
            output = raw.get("output", "") if isinstance(raw, dict) else str(raw)
            if not isinstance(output, str) or not output.strip():
                raise ValueError("Empty agent output")
            output = scrub_forbidden_fields(output.strip())
            return AgentCallResult(
                text=output,
                model=model_name,
                latency_ms=elapsed,
                used_real_llm=True,
            )
        except Exception:
            elapsed = int((time.perf_counter() - t0) * 1000)
            return AgentCallResult(
                text=fallback_text,
                model=f"{model_name}(fallback)",
                latency_ms=elapsed,
                used_real_llm=False,
            )

    async def assess_morning_silence(
        self,
        profile: ElderProfile,
        signals_summary: str,
        memory_context: str,
    ) -> AgentCallResult:
        """SafetyAnalystAgent: assess whether morning inactivity is genuinely risky."""
        prompt = (
            f"你是《百家安》平安研判智能体。用 check_sensor_health 核对设备健康，结合已预取的个人基线。请根据以下信息做简明风险判断（60字以内，直接给结论与原因）：\n"
            f"- 老人：{profile.name}（{profile.age}岁，居住方式：{profile.living_mode}）\n"
            f"- 个人作息基线：{profile.baseline_summary}\n"
            f"- 长期记忆：\n{memory_context}\n"
            f"- 今日多源信号：{signals_summary}\n"
            f"请输出：风险等级（高/中/低）+ 一句话原因 + 是否建议音箱先问一句。"
        )
        fallback = f"风险等级：高。平时 {profile.baseline_kettle_time} 烧水，当前未确认活动，建议音箱先温和问候确认。"
        return await self._invoke_agent(
            "baijiaan_safety_analyst",
            "safety_analyst_agent",
            "多信号融合与个人作息基线平安研判智能体",
            prompt,
            fallback,
            fast=False,
        )

    async def craft_dialect_greeting(self, profile: ElderProfile, reason: str) -> AgentCallResult:
        """EmpathySpeakerAgent: turn system alert into respectful, dialect-flavored speech."""
        prompt = (
            f"你是《百家安》沟通话术智能体。请把以下关怀提醒改写成一句自然、体面、带一点{profile.dialect}亲切口吻的语音问候（35字以内）。\n"
            f"原则：1) 绝对不说“你儿子让我盯着你”或“检测到异常”；2) 称呼“{profile.name}”；3) 引导对方只需回一句“好着呢”。\n"
            f"背景：{reason}"
        )
        fallback = f"{profile.name}，早上好呀！今儿咋还没听见您烧水嘞？要是好着呢，您应我一声就行。"
        return await self._invoke_agent(
            "baijiaan_empathy_speaker",
            "empathy_speaker_agent",
            "适老化中立第三方方言沟通话术智能体",
            prompt,
            fallback,
            fast=True,
        )

    async def classify_elder_reply(self, profile: ElderProfile, reply_text: str) -> tuple[dict[str, Any], AgentCallResult]:
        """Companion/Safety classifier: understand elder's reply, detect safety and health signals."""
        prompt = (
            f"你是《百家安》老人回复理解智能体。老人（{profile.name}）在语音问候后回复了：「{reply_text}」。\n"
            f"请严格输出一个合法 JSON 对象（不要加 markdown 代码块），包含字段：\n"
            f'- "is_safe": true 或 false（老人是否平安、是否可解除本次告警）\n'
            f'- "health_note": 字符串（如果提到咳嗽/腿疼/头晕/没睡好等不适，提炼一句话；没有则为空字符串）\n'
            f'- "baseline_note": 字符串（如果提到起晚了/周末出门/去亲戚家等习惯，提炼一句话以便减少以后误报；没有则为空字符串）\n'
            f'- "reply_to_elder": 字符串（25字以内温和回应老人的一句话）'
        )
        safe_heur = safe_reply(reply_text)
        health_heur = "提到身体有不适信号，需记入健康周报提醒子女关心。" if any(
            k in reply_text for k in ("疼", "痛", "咳", "晕", "不舒服", "没睡好")
        ) else ""
        baseline_heur = f"老人反馈「{reply_text}」，保留作息反馈供后续核对。" if "起晚" in reply_text else ""
        fallback_obj = {
            "is_safe": safe_heur,
            "health_note": health_heur,
            "baseline_note": baseline_heur,
            "reply_to_elder": "好嘞奶奶，您慢慢歇着，不打扰您啦！" if safe_heur else "奶奶您别动，我马上帮您联系孩子和邻居！",
        }
        res = await self._invoke_agent(
            "baijiaan_reply_classifier",
            "elder_reply_classifier_agent",
            "理解老人语音回应并提取平安与健康信号",
            prompt,
            json.dumps(fallback_obj, ensure_ascii=False),
            fast=True,
            untrusted_input=reply_text,
        )
        if res.guardrail_flagged:
            return fallback_obj, res
        try:
            raw_json = res.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict) and type(parsed.get("is_safe")) is bool:
                return parsed, res
        except Exception:
            pass
        return fallback_obj, res

    async def analyze_money_risk(
        self,
        profile: ElderProfile,
        signal_desc: str,
        memory_context: str,
        untrusted_text: str = "",
    ) -> AgentCallResult:
        """MoneyGuardAgent: neutral third-party anti-scam advice citing SAMR/CCA guidance."""
        prompt = (
            f"你是《百家安》钱袋子守护智能体（中立第三方身份）。\n"
            f"- 老人：{profile.name}（子女：{profile.child_name}）\n"
            f"- 消费基线与记忆：\n{memory_context}\n"
            f"- 监测到的风险组合信号：{signal_desc}\n"
            f"请用温和、体面、绝不说教的语气，生成一段语音提醒（70字以内）：\n"
            f"1) 站在老人一边，不说“你被骗了”或“你儿子不让你买”；\n"
            f"2) 顺带引用权威提示（如市场监管局和中消协提醒核验‘蓝帽子’标志，或凡称公检法要求转账均为诈骗）；\n"
            f"3) 建议先停一停、给{profile.child_name}打个电话核实。"
        )
        fallback = (
            f"{profile.name}，刚才这通陌生来电加上大额操作有点不寻常。国家反诈和市场监管局都提醒过，"
            f"凡是催着转账或者没‘蓝帽子’标志的高价保健品，咱先不急着付，缓两分钟跟孩子商量下更稳妥。"
        )
        return await self._invoke_agent(
            "baijiaan_money_guard",
            "money_guard_agent",
            "组合风险诈骗预警与中立第三方体面劝说智能体",
            prompt,
            fallback,
            fast=False,
            untrusted_input=untrusted_text + "\n" + signal_desc,
        )

    async def generate_weekly_brief(
        self,
        profile: ElderProfile,
        memory_context: str,
        recent_chat: str,
    ) -> AgentCallResult:
        """CompanionAgent: synthesize a warm weekly safety brief that nudges the child to call."""
        prompt = (
            f"你是《百家安》AI 问安陪伴智能体。请根据老人本周的作息和聊天记忆，给在外的{profile.child_name}生成一份简明的《本周平安简报》（120字以内）。\n"
            f"原则：AI 问安只是桥梁而不是替代尽孝，结尾要温和提醒子女抽空亲自打个电话。\n"
            f"- 老人：{profile.name}\n"
            f"- 本周记忆：\n{memory_context}\n"
            f"- 今日问安对话：{recent_chat}"
        )
        fallback = (
            "【百家安 · 本周平安简报】本次问安已收到回应，请抽空给家人打个电话。"
        )
        return await self._invoke_agent(
            "baijiaan_companion",
            "companion_greeting_agent",
            "每日 AI 问安与每周平安简报生成智能体",
            prompt,
            fallback,
            fast=False,
        )
