"""Only reported signals may supply facts to a money-guard advisory."""
from dataclasses import dataclass
from math import isfinite

from baijiaan.memory.store import scrub_forbidden_fields


@dataclass(frozen=True)
class MoneyRisk:
    status: str
    title: str
    detail: str
    advice: tuple[str, str]

    @classmethod
    def from_payload(cls, payload: dict) -> "MoneyRisk":
        def text(key):
            value = payload.get(key)
            return value.strip() if isinstance(value, str) else ""

        call, merchant = text("call_risk"), text("merchant_category")
        amount = payload.get("amount")
        has_amount = (type(amount) is int or (type(amount) is float and isfinite(amount))) and amount > 0
        facts = []
        if call:
            facts.append(f"可疑来电：{call}")
        if text("raw_sms_hint"):
            facts.append("收到可疑短信信号")  # Never echo the message into the prompt, card or log.
        if payload.get("opened_bank_app") is True:
            facts.append("已打开银行或支付应用")
        if has_amount:
            facts.append(f"涉及金额 {amount} 元")
        if merchant:
            facts.append(f"商户类别：{merchant}")
        detail = scrub_forbidden_fields("；".join(facts) or "收到风险提示，具体情况待核实")

        if call and not has_amount:
            return cls("CALL_RISK_ADVISORY", "可疑来电，请联系家人核实", detail, (
                "这通来电有些可疑。咱先挂断，用熟悉的号码给家人打个电话吧。",
                "这通来电得再核实一下。咱先挂断，别把验证码告诉对方。",
            ))
        if has_amount:
            if call and payload.get("large_payment") is True:
                status, title = "CHILD_NOTIFIED_ADVISORY", "可疑来电与大额支付信号"
            elif call:
                status, title = "CALL_PAYMENT_ADVISORY", "可疑来电与支付信号"
            else:
                status, title = "PAYMENT_RISK_ADVISORY", "收到支付风险提示，请核实"
            return cls(status, title, detail, (
                "咱先不急着付款，和家人一起核实一下收款人吧。",
                "咱先停一停，找家人核实一下，别把验证码告诉别人。",
            ))
        return cls("RISK_REVIEW_ADVISORY", "收到风险提示，请联系家人核实", detail, (
            "咱先别急着操作，和家人一起核实一下吧。",
            "先别点陌生链接，也别把验证码告诉别人，咱们找家人核实一下。",
        ))
