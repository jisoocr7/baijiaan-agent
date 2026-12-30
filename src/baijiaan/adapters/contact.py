"""Minimal private notifications. Never include invitation credentials or contact numbers."""

import logging
import re

import httpx

TEST_TEXT = "【百家安】联调测试、无需处理。正在验证主动通知通道，无真实求助。"
TEXT = {
    "help": "小安收到求助，请立即联系本人并核实情况。",
    "check": "问安尚未得到明确答复，请及时回拨核实。",
    "visit": "家人请求协助，请打开专属协助页查看并接单。",
    "report": "协助人已反馈，请家属查看并核实后再结束。",
    "urgent": "协助人反馈仍需帮助，请家属立即跟进。",
    "fault": "问安设备异常，请检查设备。当前无法据此判断本人情况。",
}


def push(url: str, kind: str, transport=None) -> str:
    if not url:
        return "unconfigured"
    if not re.fullmatch(
        r"https://open\.feishu\.cn/open-apis/bot/v2/hook/[\da-fA-F-]{30,48}", url
    ):
        return "invalid"
    text = TEST_TEXT if kind == "test" else "【百家安】" + TEXT[kind]

    # httpx logs full request URLs at INFO, including a bot's secret path.
    class HideBot(logging.Filter):
        def filter(self, record):
            return "/bot/v2/hook/" not in record.getMessage()

    guard = HideBot()
    log = logging.getLogger("httpx")
    log.addFilter(guard)
    try:
        with httpx.Client(timeout=5, trust_env=False, transport=transport) as client:
            r = client.post(url, json={"msg_type": "text", "content": {"text": text}})
            if r.status_code != 200:
                return "rejected"
            data = r.json()
            if not isinstance(data, dict):
                return "unknown"
            code = data.get("code", data.get("StatusCode"))
            return "accepted" if type(code) is int and code == 0 else "rejected"
    except (httpx.HTTPError, ValueError, OSError):
        return "unknown"
    finally:
        log.removeFilter(guard)
