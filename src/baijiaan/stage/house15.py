"""One in-process demonstration household. No credentials leave this adapter."""
from __future__ import annotations

import secrets

import httpx


class House15:
    def __init__(self, app):
        self._backend = app
        self._client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://127.0.0.1:5215", trust_env=False,
        )
        self._owner = {"X-BaiJiaAn-Demo": secrets.token_hex(16)}
        self._tokens = {}

    async def close(self):
        await self._client.aclose()
        self._tokens.clear()

    async def _request(self, path, body=None, who="owner"):
        if who == "owner":
            headers = self._owner
        elif who == "exchange":
            headers = {}
        else:
            if who not in self._tokens:
                role = {"role": who} if who in ("elder", "child") else {"role": "helper", "contact_id": who}
                invite = await self._request("session/invites", role)
                session = await self._request("session/exchange", {"code": invite["code"]}, "exchange")
                self._tokens[who] = session["access_token"]
            headers = {"Authorization": "Bearer " + self._tokens[who]}
        r = await self._client.request(
            "GET" if body is None else "POST", "/api/v1/" + path, headers=headers, json=body,
        )
        if r.status_code == 401 and who in self._tokens:
            self._tokens.pop(who)
        r.raise_for_status()
        data = r.json()
        if data.get("ok") is False:
            raise RuntimeError(data.get("message") or data.get("summary") or "后端未接受操作")
        return data

    async def _session(self):
        room = await self._request("demo/session", {})
        if room.get("silent") is not True:
            raise RuntimeError("联调家庭必须保持静默")
        return room["snapshot"]

    async def snapshot(self):
        state = await self._session()
        alert = state["active_alert"]
        assists = []
        if alert:
            detail = await self._request(f"alerts/{alert['alert_id']}/detail", who="child")
            assists = detail["assists"]
        return {"alert": alert, "interaction": state["interaction"], "assist": assists[-1] if assists else None}

    async def sensor(self, kind: str, payload: dict) -> None:
        if kind not in {"door_open", "presence", "power", "sos_button", "co_alarm", "gas_alarm", "smoke_alarm"}:
            raise ValueError("不支持的设备事件")
        await self._session()
        result=await self._request("events", {"type": kind, "source": "plug.replay" if kind=="power" else "c3.local", "payload": payload})
        if any('设备定期自检告警' in str(row.get('stage','')) for row in result.get('traces',[])):
            raise RuntimeError('传感器自检异常')

    async def room_check(self, evidence, quick):
        # The proof is never exposed to HTTP clients. Keep it bound to this one request.
        async def local(scope, receive, send):
            await self._backend({**scope, "baijiaan.room_check":evidence},receive,send)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=local),
                                     base_url=self._client.base_url,trust_env=False) as client:
            res=await client.post("/api/v1/demo/interactive/start",params={"accelerated":quick},
                                  headers=self._owner,json={})
        if res.status_code==409:return None
        res.raise_for_status()
        return res.json()["active_alert"]

    async def act(self, id: str, person: str = "", reply: str = "") -> dict:
        alarms = {"co": "co_alarm", "gas": "gas_alarm", "smoke": "smoke_alarm"}
        risks = {"suspicious": "scam_call_warning", "scam": "scam_transfer_warning"}
        spoken = {"voiceCall": {"call_risk": "本人报告可疑来电"}, "voicePay": {}}
        presets = {"missed": "morning_anomaly_no_reply", "block": "prompt_injection_defense",
                   "fault": "mmwave_self_check_fault"}
        if id in {"reset", "start", "help", *alarms, *risks, *presets, *spoken}:
            await self._session()
            if id == "reset":
                await self._request("demo/reset", {})
                self._tokens.clear()
            elif id == "start":
                await self._request("demo/interactive/start?accelerated=true", {})
            elif id == "help":
                await self._request("events", {"source": "web_sim", "type": "sos_button", "payload": {}}, "elder")
            elif id in alarms:
                await self._request("events", {"source": "web_sim", "type": alarms[id], "payload": {}})
            elif id in presets:
                await self._request(f"scenarios/{presets[id]}/trigger", {})
            else:
                if id in spoken:
                    response = await self._request("events", {
                        "source": "xiaozhi.voice", "type": "scam_risk", "payload": spoken[id],
                    })
                else:
                    response = await self._request(f"scenarios/{risks[id]}/trigger", {})
                if (response.get("active_alert") or {}).get("category") != "scam_risk":
                    raise RuntimeError("未生成风险提醒")
            return await self.snapshot()

        state = await self.snapshot()
        alert, assist = state["alert"], state["assist"]
        if not alert or alert["resolved"]:
            raise RuntimeError("没有待处理的提醒")
        base = "alerts/" + alert["alert_id"]
        op = {"client_action_id": secrets.token_hex(16), "expected_version": alert["version"]}
        calls = {"take": "take_over", "miss": "callback_no_answer", "retry": "callback_no_answer",
                 "call": "callback_connected"}
        outcomes = {"safe": "safe", "handled": "handled", "verified": "handled", "transfer": "professional"}
        visits = {"accept": "neighbor_accepted", "arrive": "neighbor_arrived", "decline": "neighbor_unavailable",
                  "cancelVisit": "cancel_assist", "danger": "report_emergency"}
        feedback = {"well": "person_ok", "door": "no_response", "contact": "need_contact"}
        if id == "reply":
            if not reply.strip():
                raise ValueError("请提供老人原话")
            await self._request(base + "/elder-reply", {
                "reply_text": reply, "client_reply_id": secrets.token_hex(16), "channel": "web_sim",
                "utterance_id": state["interaction"].get("utterance_id"),
            }, "elder")
        elif id in calls or id in outcomes:
            op["action"] = calls.get(id, "confirm_resolution")
            if id in outcomes:
                op["outcome"] = outcomes[id]
            await self._request(base + "/child-action", op, "child")
        elif id == "invite":
            op["contact_id"] = person or "li"
            path = base + "/assists"
            if assist and assist["status"] != "closed":
                path = f"assists/{assist['assist_id']}/handoff"
                op["expected_version"] = assist["version"]
            await self._request(path, op, "child")
        elif id in visits or id in feedback:
            if not assist or assist["status"] == "closed":
                raise RuntimeError("没有待处理的协助请求")
            actor = "child" if id == "cancelVisit" else assist["contact_id"]
            if actor != "child" and person and person != actor:
                raise ValueError("协助人已变更")
            op.update(action=visits.get(id, "submit_feedback"), expected_version=assist["version"])
            if id in feedback:
                op["result"] = feedback[id]
            await self._request(f"assists/{assist['assist_id']}/actions", op, actor)
        else:
            raise ValueError("未知操作")
        return await self.snapshot()
