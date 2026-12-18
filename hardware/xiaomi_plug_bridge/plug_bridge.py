"""百家安（BaiJiaAn）米家智能插座 3 直连阿里云极简桥接工具（零第三方依赖版）

特点：
- 仅使用 Python 3 标准库（无需装 uv、无需 pip install、无需克隆整个代码仓）
- 自动绕过电脑代理，直连本地 Home Assistant 与阿里云公网后端（http://47.110.151.209:8000）
- 自动扫描 Home Assistant 里的米家插座功率实体，回车即可选中，无需手抄一长串英文 entity_id
- 支持低功率台灯/手机充电器（默认阈值 5W）与高功率电水壶/吹风机，同时识别“插座离线 unavailable”

用法：
    双击同目录「双击启动插座测试.bat」
    或命令行运行：python plug_bridge.py
    快速连通性自检：python plug_bridge.py --self-test
"""
from __future__ import annotations

import argparse
import math
import os
import re
import secrets
from urllib.parse import urlsplit
import json
from getpass import getpass
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_BACKEND = "http://47.110.151.209:8000"
DEFAULT_HA_URL = "http://127.0.0.1:8123"
DEFAULT_USER_ID = "elder_001"
CONFIG_PATH = Path(__file__).resolve().parent / "config.json"

# 禁用系统代理，防止电脑开了梯子/SOCKS5 代理导致无法访问本地 HA 或阿里云公网 IP
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _http_json(
    method: str,
    url: str,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 12.0,
) -> tuple[int, dict[str, Any]]:
    req_headers = {"Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except Exception:
            return exc.code, {"error": raw or str(exc)}


def load_config() -> dict[str, Any]:
    if CONFIG_PATH.is_file():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "backend_url": DEFAULT_BACKEND,
        "ha_url": DEFAULT_HA_URL,
        "ha_token": "",
        "plug_entity": "",
        "power_threshold_w": 5.0,
        "user_id": DEFAULT_USER_ID,
    }


def save_config(cfg: dict[str, Any]) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def check_cloud_health(backend_url: str) -> bool:
    print(f"[{_now()}] 正在检查阿里云后端连通性：{backend_url}/health ...")
    try:
        code, data = _http_json("GET", f"{backend_url.rstrip('/')}/health", timeout=8.0)
        if code == 200 and data.get("status") == "ok":
            print(
                f"  ✅ 云端在线！openJiuwen={data.get('openjiuwen_version')} | "
                f"模型={data.get('llm_model')} | LLM就绪={data.get('llm_configured')}"
            )
            return True
        print(f"  ❌ 云端返回异常：HTTP {code} -> {data}")
        return False
    except Exception as exc:
        print(f"  ❌ 无法连接阿里云后端：{exc}")
        return False


_SESSION = secrets.token_hex(16)


_SELF_TEST_SESSION = secrets.token_hex(16)


def cloud_headers(backend_url: str, *, self_test=False) -> dict[str, str]:
    if self_test:
        return {"X-BaiJiaAn-Demo": _SELF_TEST_SESSION}
    token = os.getenv("BAIJIAAN_API_TOKEN", "")
    if token:
        url = urlsplit(backend_url)
        if url.scheme != "https" and url.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("家庭凭据只允许通过 HTTPS 或本机安全隧道使用")
        return {"X-BaiJiaAn-Token": token}
    key = os.getenv("BAIJIAAN_DEMO_KEY") or _SESSION
    if not re.fullmatch("[0-9a-f]{32}", key):
        raise ValueError("演示会话格式错误")
    return {"X-BaiJiaAn-Demo": key}


def parse_power(raw_state: str):
    try:
        value = float(raw_state)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) and 0 <= value <= 1e9 else None


def post_plug_event(
    backend_url: str,
    user_id: str,
    power_w: float,
    state: str,
    device_name: str = "厨房米家智能插座3（真机）",
    online: bool = True,
    self_test: bool = False,
) -> dict[str, Any]:
    payload = {
        "user_id": user_id,
        "source": "ha.smart_plug",
        "type": "power",
        "payload": {
            "device_id": "kettle_plug_01",
            "device_name": device_name,
            "power_w": round(power_w, 2),
            "state": state,
            "online": online,
            "is_real_hardware": not self_test,
        },
    }
    code, data = _http_json("POST", f"{backend_url.rstrip('/')}/api/v1/events", body=payload, headers=cloud_headers(backend_url, self_test=self_test))
    if code != 200 or not data.get("ok"):
        raise RuntimeError(f"云端未接受采样 HTTP {code}")
    return data


def run_self_test(backend_url: str, user_id: str) -> int:
    print("=" * 62)
    print("  百家安 · 云端连通性一键自检（无需 Home Assistant）")
    print("=" * 62)
    if not check_cloud_health(backend_url):
        return 1
    try:
        res = post_plug_event(
            backend_url,
            user_id,
            power_w=1480.0,
            self_test=True,
            state="on",
            device_name="米家智能插座3（连通性自检）",
        )
        print(
            f"[{_now()}] ✅ 真机格式事件上报成功！"
            f"\n    路由决策: {res.get('route')}"
            f"\n    后端摘要: {res.get('summary')}"
        )
        code, snap = _http_json("GET", f"{backend_url.rstrip('/')}/api/v1/dashboard/{user_id}", headers=cloud_headers(backend_url, self_test=True))
        if code == 200:
            for dev in snap.get("devices", []):
                if dev.get("device_id") == "kettle_plug_01":
                    print(
                        f"    云端设备卡实时状态: {dev.get('name')} | {dev.get('last_value')} | "
                        f"真机标识={dev.get('is_real_hardware')}"
                    )
                    if "1480.0W" in dev.get("last_value", "") and not dev.get("is_real_hardware"):
                        return 0
        raise RuntimeError("未在演示会话核对到自检采样")
    except Exception as exc:
        print(f"[{_now()}] ❌ 上报失败：{exc}")
        return 1


def discover_power_entities(ha_url: str, ha_token: str) -> list[dict[str, Any]]:
    headers = {"Authorization": f"Bearer {ha_token}"}
    code, states = _http_json("GET", f"{ha_url.rstrip('/')}/api/states", headers=headers, timeout=10.0)
    if code == 401:
        raise RuntimeError("Home Assistant 令牌无效（HTTP 401），请重新在 HA 左下角头像处生成「长期访问令牌」。")
    if code != 200 or not isinstance(states, list):
        raise RuntimeError(f"读取 Home Assistant 状态失败（HTTP {code}）：{states}")

    candidates: list[dict[str, Any]] = []
    for item in states:
        eid = str(item.get("entity_id", ""))
        attrs = item.get("attributes") or {}
        unit = str(attrs.get("unit_of_measurement", "")).strip()
        dev_class = str(attrs.get("device_class", "")).strip().lower()
        friendly = str(attrs.get("friendly_name", eid))
        score = 0
        if dev_class == "power" or unit.upper() == "W":
            score += 5
        if any(k in eid.lower() for k in ("power", "plug", "socket", "chuangmi", "zncz", "cuco")):
            score += 3
        if eid.startswith("sensor."):
            score += 1
        if score >= 4:
            candidates.append(
                {
                    "entity_id": eid,
                    "friendly_name": friendly,
                    "state": str(item.get("state", "")),
                    "unit": unit,
                    "score": score,
                }
            )
    candidates.sort(key=lambda x: (-x["score"], x["entity_id"]))
    return candidates


def poll_xiaomi_plug(cfg: dict[str, Any]) -> None:
    backend_url = cfg["backend_url"]
    ha_url = cfg["ha_url"]
    ha_token = cfg["ha_token"]
    entity_id = cfg["plug_entity"]
    threshold_w = float(cfg.get("power_threshold_w", 5.0))
    user_id = cfg.get("user_id", DEFAULT_USER_ID)
    ha_headers = {"Authorization": f"Bearer {ha_token}"}

    print("\n" + "=" * 62)
    print("  🚀 已启动米家插座 3 实时桥接（按 Ctrl+C 停止）")
    print(f"  Home Assistant : {ha_url}")
    print(f"  监测实体       : {entity_id}")
    print(f"  通电判定阈值   : >= {threshold_w} W（台灯/手机充电/电水壶均可触发）")
    print(f"  阿里云公网后端 : {backend_url}")
    print("=" * 62)

    last_power: float | None = None
    last_state: str | None = None
    last_push_ts = 0.0

    try:
        while True:
            try:
                code, st = _http_json(
                    "GET",
                    f"{ha_url.rstrip('/')}/api/states/{entity_id}",
                    headers=ha_headers,
                    timeout=8.0,
                )
                if code != 200:
                    print(f"[{_now()}] ⚠️ 读取 HA 实体失败 HTTP {code}: {st}")
                    time.sleep(3.0)
                    continue

                raw_state = str(st.get("state", "")).strip().lower()
                now_ts = time.time()

                # 明确区分「离线/不可用」与「0W 正常待机」
                power_w = parse_power(raw_state)
                if power_w is None:
                    if last_state != "offline" or (now_ts - last_push_ts) >= 30.0:
                        res = post_plug_event(
                            backend_url,
                            user_id,
                            power_w=0.0,
                            state="offline",
                            device_name="米家智能插座3（离线/信号不可用）",
                            online=False,
                        )
                        last_state, last_power, last_push_ts = "offline", None, now_ts
                        print(
                            f"[{_now()}] ⚠️ 插座状态为 {raw_state!r}（设备离线/信号缺失，不误判为 0W）"
                            f" -> 已同步云端 ({res.get('route')})"
                        )
                else:
                    cur_state = "on" if power_w >= threshold_w else "off"
                    changed = (
                        last_state != cur_state
                        or last_power is None
                        or abs(power_w - last_power) >= 1.0
                        or (now_ts - last_push_ts) >= 30.0
                    )
                    if changed:
                        res = post_plug_event(
                            backend_url,
                            user_id,
                            power_w=power_w,
                            state=cur_state,
                            online=True,
                        )
                        last_state, last_power, last_push_ts = cur_state, power_w, now_ts
                        label = "通电运行中" if cur_state == "on" else "待机中"
                        print(
                            f"[{_now()}] 🔌 实时功率 {power_w:7.1f} W（{label}）"
                            f" -> 已上报云端 | route={res.get('route')} | {res.get('summary')}"
                        )
            except Exception as exc:
                print(f"[{_now()}] ⚠️ 本轮采样异常（2 秒后自动重试）：{exc}")
            time.sleep(2.0)
    except KeyboardInterrupt:
        print(f"\n[{_now()}] 已停止插座实时桥接。")


def interactive_setup_and_run() -> None:
    cfg = load_config()
    print("=" * 62)
    print("  百家安（BaiJiaAn）· 米家智能插座 3 直连阿里云测试工具")
    print("=" * 62)
    print(f"  当前阿里云后端：{cfg['backend_url']}")
    print(f"  当前本地 HA   ：{cfg['ha_url']}")
    if cfg.get("plug_entity"):
        print(f"  已记忆插座实体：{cfg['plug_entity']}（阈值 {cfg.get('power_threshold_w', 5.0)}W）")
    print("-" * 62)
    print("  [1] 启动米家插座 3 实时功率桥接（本地 HA → 阿里云后端）")
    print("  [2] 先测云端连通性（无需 HA，一键发测试功率看云端反应）")
    print("  [3] 触发「晨间未烧水异常」演示（隔离演示，不发群通知）")
    print("  [4] 重新填写 Home Assistant 地址 / 令牌 / 功率阈值")
    print("-" * 62)
    choice = input("请输入数字选择 [默认 1]: ").strip() or "1"

    if choice == "2":
        run_self_test(cfg["backend_url"], cfg.get("user_id", DEFAULT_USER_ID))
        return

    if choice == "3":
        if not check_cloud_health(cfg["backend_url"]):
            return
        print(f"[{_now()}] 正在调用阿里云 openJiuwen 触发「晨间未烧水异常」（静默演示）...")
        code, data = _http_json(
            "POST",
            f"{cfg['backend_url'].rstrip('/')}/api/v1/scenarios/morning_anomaly_no_reply/trigger",
            body={},
            headers=cloud_headers(cfg["backend_url"], self_test=True),
            timeout=30.0,
        )
        print(f"[{_now()}] HTTP {code} | ok={data.get('ok')} | feishu_notified={data.get('feishu_notified')}")
        if data.get("ok") and not data.get("feishu_notified"):
            print("  ✅ 已完成隔离演示。")
        return

    if choice == "4" or not cfg.get("ha_token"):
        ha_url = input(f"Home Assistant 地址 [默认 {cfg['ha_url']}]: ").strip()
        if ha_url:
            cfg["ha_url"] = ha_url
        token = getpass("请粘贴 Home Assistant 长期访问令牌（HA 左下角头像 → 安全 → 长期访问令牌）:\n> ").strip()
        if token:
            cfg["ha_token"] = token
        th = input(f"判定通电的最小功率(W) [默认 {cfg.get('power_threshold_w', 5.0)}，台灯用 5 即可]: ").strip()
        if th:
            try:
                cfg["power_threshold_w"] = float(th)
            except ValueError:
                pass
        cfg["plug_entity"] = ""
        save_config(cfg)

    if not check_cloud_health(cfg["backend_url"]):
        return

    if not cfg.get("plug_entity"):
        print(f"\n[{_now()}] 正在自动扫描 Home Assistant 里的功率实体...")
        try:
            cands = discover_power_entities(cfg["ha_url"], cfg["ha_token"])
        except Exception as exc:
            print(f"  ❌ 扫描失败：{exc}")
            print("  提示：请确认 Home Assistant 已启动、已在浏览器能打开 http://127.0.0.1:8123，且令牌无多余空格。")
            return
        if not cands:
            print("  ⚠️ 未自动扫到带 W 单位的功率实体，请手输实体 ID（如 sensor.xxx_electric_power）：")
            eid = input("> ").strip()
            if not eid:
                return
            cfg["plug_entity"] = eid
        else:
            print("  已扫描到以下疑似插座功率实体：")
            for idx, c in enumerate(cands[:12], 1):
                print(f"    [{idx}] {c['entity_id']}  （{c['friendly_name']} | 当前={c['state']} {c['unit']}）")
            sel = input("请输入序号选择 [默认 1]，或直接粘贴完整 entity_id: ").strip() or "1"
            if sel.isdigit() and 1 <= int(sel) <= len(cands[:12]):
                cfg["plug_entity"] = cands[int(sel) - 1]["entity_id"]
            else:
                cfg["plug_entity"] = sel
        save_config(cfg)
        print(f"  ✅ 已保存实体配置到 {CONFIG_PATH.name}，下次启动直接秒连！")

    poll_xiaomi_plug(cfg)


def main() -> int:
    parser = argparse.ArgumentParser(description="百家安 · 米家智能插座 3 直连阿里云极简桥接工具")
    parser.add_argument("--self-test", action="store_true", help="无需 Home Assistant，直接测试阿里云连通性")
    parser.add_argument("--backend", default=DEFAULT_BACKEND, help="阿里云后端地址")
    parser.add_argument("--user-id", default=DEFAULT_USER_ID, help="用户 ID")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test(args.backend, args.user_id)
    interactive_setup_and_run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
