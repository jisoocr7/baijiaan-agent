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
from .money_guard import MoneyRisk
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
            f"用亲切的{profile.dialect}向{profile.name}道早安，问问今天感觉如何。"
            "只说问候本身，最多二十四字。不要催起床、追问烧水、提监测或预设对方平安。"
        )
        fallback = f"{profile.name}，早上好。今儿感觉咋样？" if profile.dialect == "河南话" else f"{profile.name}，早上好。今天感觉怎么样？"
        result = await self._invoke_agent(
            "baijiaan_empathy_speaker",
            "empathy_speaker_agent",
            "适老化中立第三方方言沟通话术智能体",
            prompt,
            fallback,
            fast=True,
        )
        words = result.text.strip()
        if (not words or len(words) > 24 or profile.name not in words
                or any(x in words for x in ("烧水", "监测", "检测", "异常", "好着呢", "没事", "\n"))):
            result.text = fallback
        return result

    @staticmethod
    def remember_reply(text: str) -> list[tuple[str, str]]:
        """Only record facts in a verified answer. A one-off remark never changes a schedule."""
        notes = []
        if any(word in text for word in ("起晚", "睡过头", "睡懒觉")):
            notes.append(("feedback", "本人说今天起得晚。"))
        for phrase in ("有点咳嗽", "有点累", "有点困"):
            if phrase in text:
                notes.append(("health", f"本人说今天{phrase}。"))
        return notes

    async def classify_elder_reply(self, profile: ElderProfile, reply_text: str) -> tuple[dict[str, Any], AgentCallResult]:
        """The model can veto confirmation. No generated personal history is accepted."""
        prompt = (
            f"老人（{profile.name}）在问候后回复了：「{reply_text}」。"
            '只有本人明确表示平安、没有求助或危险时才判定为 true。'
            '仅输出 JSON 对象 {"is_safe": true} 或 {"is_safe": false}。'
        )
        fallback_obj = {"is_safe": safe_reply(reply_text)}
        res = await self._invoke_agent(
            "baijiaan_reply_classifier",
            "elder_reply_classifier_agent",
            "核对本人回应是否明确表示平安",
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
        risk: MoneyRisk,
        memory_context: str,
        untrusted_text: str = "",
    ) -> AgentCallResult:
        """The agent selects advice. Only the event supplies facts for speech."""
        prompt = (
            "你是百家安钱袋子守护智能体。根据本次风险信号，为老人选择最合适的温和提醒。"
            "仅返回 A 或 B，不补充事实。\n"
            f"本次信号：{risk.detail}\n背景记忆：{memory_context}\n"
            f"A：{risk.advice[0]}\nB：{risk.advice[1]}"
        )
        result = await self._invoke_agent(
            "baijiaan_money_guard",
            "money_guard_agent",
            "组合风险诈骗预警与中立第三方体面劝说智能体",
            prompt,
            "A",
            fast=False,
            untrusted_input=untrusted_text + "\n" + risk.detail,
        )
        if not result.guardrail_flagged:
            message = risk.advice[1] if result.text.strip() == "B" else risk.advice[0]
            result.text = f"{profile.name}，{message}"
        return result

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
