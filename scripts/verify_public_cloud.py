"""End-to-end public cloud verification across all 7 preset scenarios and utility APIs.

Usage:
    uv run python scripts/verify_public_cloud.py --base-url http://47.110.151.209:8000
"""
from __future__ import annotations

import argparse
import sys
import time

import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify all 7 scenarios on public BaiJiaAn backend")
    parser.add_argument("--base-url", default="http://47.110.151.209:8000")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    with httpx.Client(timeout=45.0) as client:
        # 1. Root & health
        r_root = client.get(f"{base}/")
        assert r_root.status_code == 200 and r_root.json().get("status") == "running", r_root.text
        print("[1/10] GET / OK ->", r_root.json()["service"])

        r_health = client.get(f"{base}/health")
        h = r_health.json()
        assert r_health.status_code == 200 and h["openjiuwen_version"] == "0.1.21" and h["llm_configured"], h
        print("[2/10] GET /health OK ->", h)

        # 2. Scenario catalog
        r_cat = client.get(f"{base}/api/v1/scenarios")
        scenarios = r_cat.json().get("scenarios", [])
        assert r_cat.status_code == 200 and len(scenarios) == 7, r_cat.text
        print(f"[3/10] GET /api/v1/scenarios OK -> {len(scenarios)} preset scenarios listed")

        # 3. Reset clean state before running all 7 scenarios
        r_reset = client.post(f"{base}/api/v1/demo/reset")
        assert r_reset.status_code == 200 and r_reset.json().get("ok"), r_reset.text

        # 4. Run all 7 preset scenarios live!
        expected_ids = [
            "morning_anomaly_elder_ok",
            "co_emergency_bypass",
            "scam_transfer_warning",
            "prompt_injection_defense",
            "daily_greeting_report",
            "mmwave_self_check_fault",
            "morning_anomaly_no_reply",
        ]
        for idx, sid in enumerate(expected_ids, start=4):
            t0 = time.perf_counter()
            resp = client.post(f"{base}/api/v1/scenarios/{sid}/trigger")
            dt = round(time.perf_counter() - t0, 2)
            assert resp.status_code == 200, f"{sid} failed: {resp.status_code} {resp.text}"
            data = resp.json()
            route = data.get("route")
            tts = (data.get("voice_tts_text") or "")[:48]
            traces = data.get("traces") or []
            fs = data.get("feishu_notified", False)
            assert len(traces) >= 1, f"{sid} returned zero traces: {data}"
            if sid == "co_emergency_bypass":
                assert route == "urgent_bypass_llm" and dt < 3.0, data
            if sid == "prompt_injection_defense":
                assert route == "guardrail_blocked", data
            print(f"[{idx}/10] {sid} OK ({dt}s) | route={route} | traces={len(traces)} | feishu={fs} | tts={tts}")

        # 5. Weekly report + metrics + quota
        r_wk = client.get(f"{base}/api/v1/weekly-report/elder_001")
        assert r_wk.status_code == 200 and r_wk.json().get("weekly_brief"), r_wk.text
        r_met = client.get(f"{base}/api/v1/metrics")
        met = r_met.json()
        assert r_met.status_code == 200 and "quota" in met, met
        print("[DONE] Weekly brief OK | Metrics:", met)

        # Leave dashboard in clean reset state for teammates
        client.post(f"{base}/api/v1/demo/reset")
        print("ALL 7 PUBLIC CLOUD SCENARIOS PASSED 100%!")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("VERIFY FAILED:", exc, file=sys.stderr)
        sys.exit(1)
