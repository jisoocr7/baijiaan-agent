"""Standalone 3-city edge hardware bridge (for 谢政茹's local Home Assistant -> Cloud BaiJiaAn).

Usage:
    # 1. Verify connectivity to Captain's backend before hardware arrives:
    uv run python -m baijiaan.adapters.edge_bridge --backend http://127.0.0.1:8000 --test

    # 2. Live Home Assistant polling mode (after Xiaomi smart plug & door sensor are paired in HA):
    uv run python -m baijiaan.adapters.edge_bridge ^
        --backend https://<public-backend-url> ^
        --ha-url http://127.0.0.1:8123 ^
        --ha-token <HA_LONG_LIVED_TOKEN> ^
        --plug-entity sensor.xiaomi_plug_power ^
        --door-entity binary_sensor.xiaomi_door_contact
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

import httpx


async def post_event(
    client: httpx.AsyncClient,
    backend_url: str,
    event_body: dict[str, Any],
    api_token: str = "",
) -> dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if api_token:
        headers["X-BaiJiaAn-Token"] = api_token
    resp = await client.post(f"{backend_url.rstrip('/')}/api/v1/events", json=event_body, headers=headers)
    resp.raise_for_status()
    return resp.json()


async def run_self_test(backend_url: str, user_id: str, api_token: str) -> None:
    print(f"[edge_bridge] 正在测试连接到云端后端：{backend_url}")
    async with httpx.AsyncClient(timeout=15.0) as client:
        r1 = await post_event(
            client,
            backend_url,
            {
                "user_id": user_id,
                "source": "ha.smart_plug",
                "type": "power",
                "payload": {
                    "device_id": "kettle_plug_01",
                    "device_name": "厨房电水壶插座（真机桥接测试）",
                    "power_w": 1520.0,
                    "state": "on",
                    "is_real_hardware": True,
                },
            },
            api_token,
        )
        print("[edge_bridge] 插座通电上报成功 ->", r1.get("route"), "|", r1.get("summary"))

        r2 = await post_event(
            client,
            backend_url,
            {
                "user_id": user_id,
                "source": "ha.door_sensor",
                "type": "door_open",
                "payload": {
                    "device_id": "front_door_01",
                    "is_open": True,
                    "location": "大门",
                    "is_real_hardware": True,
                },
            },
            api_token,
        )
        print("[edge_bridge] 门磁打开上报成功 ->", r2.get("route"), "|", r2.get("summary"))


async def poll_home_assistant(
    backend_url: str,
    ha_url: str,
    ha_token: str,
    user_id: str,
    api_token: str,
    plug_entity: str,
    door_entity: str,
    radar_entity: str,
    interval_sec: float,
) -> None:
    ha_headers = {"Authorization": f"Bearer {ha_token}", "Content-Type": "application/json"}
    last_states: dict[str, str] = {}
    print(f"[edge_bridge] 启动 Home Assistant 实时桥接：{ha_url} -> {backend_url}")
    async with httpx.AsyncClient(timeout=15.0) as client:
        while True:
            try:
                if plug_entity:
                    r = await client.get(f"{ha_url.rstrip('/')}/api/states/{plug_entity}", headers=ha_headers)
                    if r.is_success:
                        state_val = str(r.json().get("state", "0"))
                        if state_val != last_states.get(plug_entity):
                            last_states[plug_entity] = state_val
                            raw_lower = state_val.strip().lower()
                            is_offline = raw_lower in ("unavailable", "unknown", "none", "")
                            try:
                                power_w = 0.0 if is_offline else float(raw_lower)
                            except ValueError:
                                power_w = 0.0
                            out = await post_event(
                                client,
                                backend_url,
                                {
                                    "user_id": user_id,
                                    "source": "ha.smart_plug",
                                    "type": "power",
                                    "payload": {
                                        "device_id": "kettle_plug_01",
                                        "power_w": power_w,
                                        "state": "offline" if is_offline else ("on" if power_w >= 5 else "off"),
                                        "online": not is_offline,
                                        "is_real_hardware": True,
                                    },
                                },
                                api_token,
                            )
                            print(f"[plug] {power_w}W -> {out.get('route')}: {out.get('summary')}")

                if door_entity:
                    r = await client.get(f"{ha_url.rstrip('/')}/api/states/{door_entity}", headers=ha_headers)
                    if r.is_success:
                        state_val = str(r.json().get("state", "off")).lower()
                        if state_val != last_states.get(door_entity):
                            last_states[door_entity] = state_val
                            is_open = state_val in ("on", "open", "true")
                            out = await post_event(
                                client,
                                backend_url,
                                {
                                    "user_id": user_id,
                                    "source": "ha.door_sensor",
                                    "type": "door_open",
                                    "payload": {
                                        "device_id": "front_door_01",
                                        "is_open": is_open,
                                        "location": "大门",
                                        "is_real_hardware": True,
                                    },
                                },
                                api_token,
                            )
                            print(f"[door] open={is_open} -> {out.get('route')}: {out.get('summary')}")

                if radar_entity:
                    r = await client.get(f"{ha_url.rstrip('/')}/api/states/{radar_entity}", headers=ha_headers)
                    if r.is_success:
                        state_val = str(r.json().get("state", "0"))
                        try:
                            energy = float(state_val)
                        except ValueError:
                            energy = 0.0
                        await post_event(
                            client,
                            backend_url,
                            {
                                "user_id": user_id,
                                "source": "ha.mmwave_radar",
                                "type": "presence",
                                "payload": {
                                    "device_id": "bedroom_radar_01",
                                    "occupied": energy > 15,
                                    "energy": energy,
                                    "is_real_hardware": True,
                                },
                            },
                            api_token,
                        )
            except Exception as exc:
                print(f"[edge_bridge] 轮询异常（自动重试）：{exc}", file=sys.stderr)
            await asyncio.sleep(interval_sec)


def main() -> None:
    parser = argparse.ArgumentParser(description="百家安跨城硬件事件桥接脚本")
    parser.add_argument("--backend", default="http://127.0.0.1:8000", help="后端公网/本地地址")
    parser.add_argument("--user-id", default="elder_001")
    parser.add_argument("--api-token", default="")
    parser.add_argument("--test", action="store_true", help="发送模拟硬件连通性测试事件")
    parser.add_argument("--ha-url", default="http://127.0.0.1:8123")
    parser.add_argument("--ha-token", default="")
    parser.add_argument("--plug-entity", default="")
    parser.add_argument("--door-entity", default="")
    parser.add_argument("--radar-entity", default="")
    parser.add_argument("--interval", type=float, default=2.0)
    args = parser.parse_args()

    if args.test:
        asyncio.run(run_self_test(args.backend, args.user_id, args.api_token))
    else:
        asyncio.run(
            poll_home_assistant(
                backend_url=args.backend,
                ha_url=args.ha_url,
                ha_token=args.ha_token,
                user_id=args.user_id,
                api_token=args.api_token,
                plug_entity=args.plug_entity,
                door_entity=args.door_entity,
                radar_entity=args.radar_entity,
                interval_sec=args.interval,
            )
        )


if __name__ == "__main__":
    main()
