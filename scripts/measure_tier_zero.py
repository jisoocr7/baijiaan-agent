"""Time local emergency decisions separately from SQLite writes and network delivery."""

import argparse
import asyncio
import json
import tempfile
from pathlib import Path
from time import perf_counter_ns

from baijiaan.agents.guardian_agents import BaiJiaAnAgentBrain
from baijiaan.config import Settings
from baijiaan.hub.event_hub import BaiJiaAnEventHub
from baijiaan.memory.store import BaiJiaAnMemoryStore
from baijiaan.schemas.events import StandardEvent


class TimingHub(BaiJiaAnEventHub):
    def _add_trace(self, *args, **kwargs):
        if kwargs.get("route") == "urgent_bypass_llm":
            self.decision_ns = perf_counter_ns()
        return super()._add_trace(*args, **kwargs)

    async def measure_push(self, uid, message):
        self.push_ns = perf_counter_ns()
        assert message["kind"] == "emergency_alert" and message["alert"]["level"] == 4

    def persist_alert(self, uid, alert, traces):
        assert self.push_ns is not None
        super().persist_alert(uid, alert, traces)


async def run(path):
    with tempfile.TemporaryDirectory() as tmp, path.open("x", encoding="utf8") as f:
        cfg = Settings(llm_api_key="", feishu_webhook_url="", api_token="", db_path=Path(tmp) / "perf.db")
        brain = BaiJiaAnAgentBrain(cfg)

        async def forbidden(*args, **kw):
            raise AssertionError("Unexpected model invocation")

        brain._invoke_agent = forbidden
        hub = TimingHub(BaiJiaAnMemoryStore(cfg.db_path), brain)
        hub._on_broadcast = hub.measure_push
        try:
            for i in range(100):
                for kind in ("co_alarm", "gas_alarm", "smoke_alarm", "sos_button", "voice_sos"):
                    event = StandardEvent(source="fixture", type=kind, user_id="elder_001")
                    hub.push_ns = hub.decision_ns = None
                    start = perf_counter_ns()
                    result = await hub.ingest_event(event)
                    stop = perf_counter_ns()
                    assert result.route == "urgent_bypass_llm" and result.active_alert.level == 4
                    assert not result.feishu_notified and not result.active_alert.resolved
                    assert len(result.traces) == 1 and not hub.metrics["openjiuwen_agent"]
                    f.write(
                        json.dumps(
                            dict(
                                kind=kind,
                                trial=i + 1,
                                decision_ms=(hub.decision_ns - start) / 1e6,
                                push_ms=(hub.push_ns - start) / 1e6,
                                local_ms=(stop - start) / 1e6,
                                level=4,
                                agent_calls=0,
                            )
                        )
                        + "\n"
                    )
            print("Tier0 PASS", hub.metrics["urgent_bypass_llm"])
        finally:
            await hub.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    asyncio.run(run(parser.parse_args().output))
