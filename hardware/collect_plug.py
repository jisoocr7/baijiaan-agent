"""Read a Home Assistant watt sensor. No service calls, credentials or identifiers in output."""
import argparse
import getpass
import json
import math
import os
import re
import time
from datetime import datetime
from pathlib import Path
from urllib import request, error, parse

class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def sample(state, now):
    missing = {"ts": now, "reported": None, "watts": None, "quality": "missing"}
    if not isinstance(state, dict):
        return missing
    value = state.get("state")
    if value in ("unavailable", "unknown", None):
        return dict(missing, quality="offline")
    attrs = state.get("attributes") or {}
    if not isinstance(attrs, dict) or attrs.get("unit_of_measurement") != "W":
        return dict(missing, quality="wrong_unit")
    try:
        w = float(value)
        if isinstance(value, bool) or not math.isfinite(w) or not 0 <= w <= 10000:
            return missing
        stamp = datetime.fromisoformat(state["last_reported"].replace("Z","+00:00"))
        if not stamp.tzinfo:
            return missing
        reported = int(stamp.timestamp())
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
        return missing
    return {"ts": now, "reported": reported, "watts": round(w, 2),
            "quality": "ok" if -5 <= now-reported <= 60 else "stale"}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seconds", type=int, default=90, choices=range(60,601), metavar="60-600")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists() or args.out.suffix.lower() != ".json":
        p.error("请选择未使用的 .json 文件名")
    base = (os.getenv("HA_URL") or input("本机或可信局域网 HA 地址（含协议和端口） ").strip()).rstrip("/")
    entity = os.getenv("HA_POWER_ENTITY") or input("水壶功率实体 sensor.xxx ").strip()
    u = parse.urlsplit(base)
    if (u.scheme not in ("http","https") or not u.hostname or u.username is not None
            or u.query or u.fragment or u.path or not re.fullmatch(r"sensor\.[a-z0-9_]+",entity)):
        p.error("请核对 HA 地址及功率实体")
    token = os.getenv("HA_TOKEN") or getpass.getpass("本机 HA 令牌（不回显） ").strip()
    if not token:
        p.error("未配置本机访问令牌")
    req = request.Request(base+"/api/states/"+entity,headers={"Authorization":"Bearer "+token})
    client = request.build_opener(request.ProxyHandler({}), NoRedirect())
    rows = []
    start = time.monotonic()
    while True:
        state = None
        try:
            with client.open(req,timeout=3) as r:
                state = json.loads(r.read(262144))
        except error.HTTPError as e:
            if e.code in (401,403,404) or 300 <= e.code < 400:
                raise SystemExit("访问失败，请在本机检查实体、地址和权限。未保存数据。") from None
        except (OSError,ValueError):
            pass
        row = sample(state,int(time.time()))
        rows.append(row)
        elapsed = time.monotonic()-start
        print(f"{elapsed:.0f} 秒  {row['quality']}  {row['watts']} W",flush=True)
        if row["quality"] == "wrong_unit":
            raise SystemExit("请选择单位为 W 的实时功率实体。")
        if elapsed >= args.seconds and rows[-1]["ts"]-rows[0]["ts"] >= args.seconds:
            break
        time.sleep(2)
    with args.out.open("x", encoding="utf-8") as f:
        json.dump({"format":"bja-plug-v1","unit":"W","samples":rows},f,allow_nan=False)
    print("采集结束。仅分享生成的 JSON，时间为 Unix 秒。")

if __name__=="__main__":
    main()
