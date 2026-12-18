"""Task-local read-only evidence. No model-supplied identity or write operations."""

from contextlib import contextmanager
from contextvars import ContextVar

from openjiuwen.core.foundation.tool import LocalFunction, ToolCard

_SCOPE = ContextVar("morning_evidence")
LABELS = {
    "get_elder_profile": "查询当前家庭授权的语言偏好和居住方式",
    "get_device_snapshot": "查询传感器最近一次实测状态",
    "get_activity_history": "查询近期晨间活动记录",
    "get_personal_baseline": "查询个人晨间基线和检查时刻",
    "check_sensor_health": "查询本次物联网连接器的设备健康判定，不重复采样",
    "get_alert_timeline": "查询当前告警的级别和处理时间",
}


@contextmanager
def evidence_scope(values):
    calls = []
    token = _SCOPE.set((values, calls))
    try:
        yield calls
    finally:
        _SCOPE.reset(token)


def _make(name, label):
    async def read():
        values, calls = _SCOPE.get()
        calls.append(name)
        return values[name]

    return LocalFunction(
        card=ToolCard(
            id="bja_" + name,
            name=name,
            description=label,
            input_params={"type": "object", "properties": {}, "additionalProperties": False},
        ),
        func=read,
    )


TOOLS = {name: _make(name, label) for name, label in LABELS.items()}
