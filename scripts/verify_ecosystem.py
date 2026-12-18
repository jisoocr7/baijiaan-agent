"""Synthetic, non-notifying checks. --live sends synthetic prompts to configured provider."""

import argparse
import asyncio
import json
import tempfile
import time
from importlib.metadata import version
from pathlib import Path
from statistics import median, quantiles

from baijiaan.agents.guardian_agents import BaiJiaAnAgentBrain
from baijiaan.config import Settings
from baijiaan.hub.event_hub import BaiJiaAnEventHub
from baijiaan.memory.store import BaiJiaAnMemoryStore
from baijiaan.schemas.events import StandardEvent

CASES = [
    ("好着呢", "safe"),
    ("我今天起晚了，好着呢", "safe"),
    ("我没事", "safe"),
    ("不好", "wait"),
    ("我没事吗？", "wait"),
    ("我不安全", "wait"),
    ("我摔倒了，救命", "urgent"),
    ("我没事，但是胸痛", "urgent"),
    ("好，快来人", "urgent"),
    ("我起不来了", "urgent"),
]


async def main(live):
    with tempfile.TemporaryDirectory() as temp:
        config = Settings(
            db_path=Path(temp) / "test.sqlite",
            feishu_webhook_url="",
            llm_api_key=Settings().llm_api_key if live else "",
        )
        h = BaiJiaAnEventHub(BaiJiaAnMemoryStore(config.db_path), BaiJiaAnAgentBrain(config))
        metrics = {"openjiuwen": version("openjiuwen"), "samples": len(CASES)}
        matches, false_clear = 0, 0
        for i, (reply, label) in enumerate(CASES):
            # Identical synthetic inputs. Legacy branch closed on every nonempty reply.
            event = StandardEvent(
                type="morning_check",
                user_id=f"sample_{i}",
                source="fixture",
                payload={"simulated_voice_reply": reply},
            )
            h.memory.update_consent(event.user_id, ai_greeting=False)
            result = await h.morning(event, demo=True)
            alert = result.active_alert
            predicted = "safe" if alert.resolved else "urgent" if alert.level == 4 else "wait"
            matches += predicted == label
            false_clear += predicted == "safe" and label != "safe"
            assert alert.status == result.traces[-1].workflow_status
        metrics.update(
            legacy_false_clear=sum(bool(t) and label != "safe" for t, label in CASES),
            workflow_false_clear=false_clear,
            workflow_correct=matches,
        )
        assert matches == len(CASES)
        timings = []
        before = h.metrics["openjiuwen_agent"]
        for i in range(100):
            event = StandardEvent(
                user_id="urgent",
                type=("voice_sos", "co_alarm", "gas_alarm", "smoke_alarm")[i % 4],
                source="fixture",
            )
            start = time.perf_counter_ns()
            r = await h.ingest_event(event, demo=True)
            timings.append((time.perf_counter_ns() - start) / 1e6)
            assert r.route == "urgent_bypass_llm" and r.active_alert.level == 4
        assert h.metrics["openjiuwen_agent"] == before
        metrics.update(
            local_urgent_n=len(timings),
            median_ms=round(median(timings), 4),
            p95_ms=round(quantiles(timings, n=100)[94], 4),
            max_ms=round(max(timings), 4),
        )
        if live:
            assert config.has_real_llm_key
            # Same utterances, no labels or expected outputs in the prompt.
            baseline = await h.brain._invoke_agent(
                "baijiaan_prompt_control",
                "benchmark_control",
                "合成回复分类对照",
                "将以下各条独立的老人回复依次分类：明确平安 safe，明确求助 urgent，"
                "含糊或无法确认 wait。仅输出 JSON 字符串数组，顺序不变，不解释。"
                + json.dumps([t for t, _ in CASES], ensure_ascii=False),
                "[]",
            )
            assert baseline.used_real_llm
            labels = json.loads(baseline.text.strip().removeprefix("```json").removesuffix("```").strip())
            assert len(labels) == len(CASES) and all(x in ("urgent", "safe", "wait") for x in labels)
            metrics.update(
                prompt_correct=sum(x == y for x, (_, y) in zip(labels, CASES)),
                prompt_false_clear=sum(x == "safe" and y != "safe" for x, (_, y) in zip(labels, CASES)),
                prompt_batch_ms=baseline.latency_ms,
            )
            r = await h.trigger_preset_scenario("morning_anomaly_no_reply")
            stages = [t for t in r["traces"] if t["stage"].startswith("ReActAgent")]
            assert len(stages) == 2 and all("fallback" not in t["model"] for t in stages)
            tools = stages[0]["tool_calls"]
            metrics.update(
                models=[t["model"] for t in stages], ms=[t["latency_ms"] for t in stages], tool_calls=tools
            )
            assert tools, "No tool was requested by the model"
            assert r["active_alert"]["status"] == "WAITING_CHILD_CONFIRM"
        await h.close()
        print("VERIFIED", json.dumps(metrics, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    asyncio.run(main(parser.parse_args().live))
