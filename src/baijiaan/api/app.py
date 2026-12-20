"""FastAPI backend for BaiJiaAn aligned 1:1 with docs/api_contract_v1.md."""

from __future__ import annotations

import asyncio
import secrets
import time
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import Any

import openjiuwen
from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from baijiaan.adapters.feishu import FeishuNotifier, is_verification_user
from baijiaan.agents.guardian_agents import BaiJiaAnAgentBrain
from baijiaan.agents.skill.escalation_engine import is_distress
from baijiaan.api.access import (
    HOME,
    LOCAL_ORIGIN,
    BoundedRequests,
    household,
    permitted_origin,
)
from baijiaan.api.competition import Competition
from baijiaan.api.frontend import mount_frontend
from baijiaan.api.mcp_endpoint import create_mcp_router
from baijiaan.api.rate_limit import PublicQuotaGuard
from baijiaan.config import Settings, get_settings
from baijiaan.hub.event_hub import BaiJiaAnEventHub
from baijiaan.memory.store import BaiJiaAnMemoryStore
from baijiaan.schemas.events import StandardEvent
from baijiaan.schemas.models import (
    ChildActionRequest,
    ConsentConfig,
    ConsentUpdateRequest,
    DashboardSnapshot,
    ElderReplyRequest,
    EventIngestRequest,
    EventResponse,
    MemoryItem,
)


class WebSocketManager:
    """Broadcasts live hardware/agent events to connected web consoles."""

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = {}

    async def connect(self, user_id: str, ws: WebSocket) -> None:
        self._connections.setdefault(user_id, set()).add(ws)

    def disconnect(self, user_id: str, ws: WebSocket) -> None:
        conns = self._connections.get(user_id)
        if conns and ws in conns:
            conns.remove(ws)
            if not conns:
                self._connections.pop(user_id, None)

    async def broadcast(self, user_id: str, message: dict[str, Any]) -> None:
        conns = list(self._connections.get(user_id, ()))
        for ws in conns:
            try:
                async with asyncio.timeout(1):
                    await ws.send_json(message)
            except (TimeoutError, OSError, RuntimeError, WebSocketDisconnect):
                self.disconnect(user_id, ws)


def create_app(settings: Settings | None = None, *, competition_transport=None) -> FastAPI:
    cfg = settings or get_settings()
    ws_manager = WebSocketManager()
    legacy_plug = "verify_" + secrets.token_hex(16)
    memory_store = BaiJiaAnMemoryStore(cfg.db_path)
    agent_brain = BaiJiaAnAgentBrain(cfg)
    feishu = FeishuNotifier(cfg.feishu_webhook_url)
    quota_guard = PublicQuotaGuard(
        per_minute_per_ip=cfg.per_min_rate_limit,
        daily_llm_cap=cfg.daily_llm_cap,
    )
    hub = BaiJiaAnEventHub(
        memory_store=memory_store,
        agent_brain=agent_brain,
        on_broadcast=ws_manager.broadcast,
        on_notify_child=feishu.notify,
    )

    silent = FeishuNotifier("")
    competition = Competition(cfg, ws_manager.broadcast, silent, transport=competition_transport)
    demo = BaiJiaAnEventHub(
        memory_store=BaiJiaAnMemoryStore(None),
        agent_brain=BaiJiaAnAgentBrain(
            replace(cfg, mode="sim", api_token="", feishu_webhook_url="", ha_access_token="")
        ),
        on_broadcast=competition.frame,
        on_notify_child=competition.notify,
    )
    sessions = {}
    home_quota = PublicQuotaGuard(cfg.per_min_rate_limit, cfg.daily_llm_cap)

    def channel(uid):
        return hub if uid == HOME else demo

    @asynccontextmanager
    async def lifespan(app):
        hub.restore()
        try:
            yield
        finally:
            competition.close()
            await hub.close()
            await demo.close()
            demo.memory.close()

    app = FastAPI(
        lifespan=lifespan,
        title="百家安（BaiJiaAn）智能体后端服务",
        description="基于 openJiuwen 0.1.21 生态构建的无摄像头多信号居家守护多智能体 API（支持三城分布式硬件与双模式演示）",
        version="0.1.0",
    )

    app.add_middleware(BoundedRequests)
    # Enable CORS for 3-city cross-origin frontend development & online judge demo
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=LOCAL_ORIGIN,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id"],
    )

    # Mount standards-compliant Streamable HTTP MCP endpoint (/mcp) for Agentic Hub remote-mcp connector
    def trace_context(request):
        uid = authorize(request, HOME, demo_only=True)
        alert_id = request.headers["X-BaiJiaAn-Alert"]
        active = demo._alerts.get(uid)
        if not active or active.alert_id != alert_id:
            raise HTTPException(404, "Unknown alert")
        _enforce_rate(request)

        def record(name, elapsed):
            demo._audit[uid].append({"alert_id": alert_id, "source": "mcp", "kind": "tools/call",
                                        "stage": name, "latency_ms": elapsed, "ts": demo._now_hms(),
                                        "status": "completed", "tool_calls": [name]})
        return record

    app.include_router(create_mcp_router(trace_context=trace_context))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Validation errors may otherwise echo private input, including raw texts.
        return JSONResponse(
            {"detail": [{"loc": e["loc"], "type": e["type"]} for e in exc.errors()]}, status_code=422
        )

    @app.middleware("http")
    async def private_response(request, call_next):
        try:
            response = await call_next(request)
        finally:
            uid = getattr(request.state, "mutating_demo", None)
            if uid:
                competition.busy[uid] -= 1
                if not competition.busy[uid]:
                    del competition.busy[uid]
        if request.url.path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def _client_ip(request: Request) -> str:
        return request.client.host if request.client else "unknown"

    def _enforce_rate(request: Request, uses_llm: bool = False, *, home=False) -> None:
        guard = home_quota if home else quota_guard
        allowed, retry_after = guard.check_ip_rate(_client_ip(request))
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail=f"请求过于频繁，请 {retry_after} 秒后再试（保护云端模型额度）。",
            )
        if uses_llm:
            ok_day, info = guard.check_and_consume_llm()
            if not ok_day:
                raise HTTPException(
                    status_code=429,
                    detail=f"今日云端演示大模型调用已达安全上限（{info['used']}/{info['cap']}），明日自动重置。",
                )

    def authorize(request, user_id, *, demo_only=False, demo_key=None):
        uid = household(request, user_id, cfg, demo_only=demo_only, demo_key=demo_key)
        if uid != HOME:
            now = time.monotonic()
            if uid not in sessions:
                _enforce_rate(request)
            for old, stamp in list(sessions.items()):
                if now - stamp > 7200 and old not in ws_manager._connections:
                    demo.expire_demo(old)
                    competition.clear(old, forget=True)
                    sessions.pop(old)
            if uid not in sessions and len(sessions) >= 512:
                raise HTTPException(429, "Public session limit")
            competition.check_channel(request, uid)
            sessions[uid] = now
            if (isinstance(request, Request) and request.method != "GET"
                    and not request.url.path.startswith("/api/v1/demo/competition/")
                    and not getattr(request.state, "mutating_demo", None)):
                request.state.mutating_demo = uid
                competition.busy[uid] += 1
        return uid

    @app.get("/")
    async def root() -> dict[str, Any]:
        return {
            "service": "百家安（BaiJiaAn）居家守护多智能体后端",
            "team": "百事可安队（openJiuwen 首届智能体创新大赛 · 复赛）",
            "openjiuwen_version": openjiuwen.__version__,
            "status": "running",
            "endpoints": {
                "swagger_docs": "/docs",
                "frontend": "/demo/",
                "frontend_status": "/api/v1/frontend/status",
                "demo_notifications": "/api/v1/demo/notifications",
                "health": "/health",
                "preset_scenarios": "/api/v1/scenarios",
                "dashboard": "/api/v1/dashboard/elder_001",
                "weekly_report": "/api/v1/weekly-report/elder_001",
                "metrics": "/api/v1/metrics",
                "mcp_connector": "/mcp",
            },
        }

    @app.get("/health")
    async def health(user_id: str = "") -> dict[str, Any]:
        return {
            "status": "ok",
            "verification_silent": is_verification_user(user_id) and not competition.enabled(user_id),
            "service": "baijiaan-agent",
            "openjiuwen_version": openjiuwen.__version__,
            "llm_configured": cfg.has_real_llm_key,
            "llm_model": cfg.llm_model_name,
            "llm_fast_model": cfg.llm_fast_model_name,
            "mode": cfg.mode,
        }

    @app.get("/api/v1/scenarios")
    async def list_scenarios() -> dict[str, Any]:
        return {"ok": True, "scenarios": hub.list_scenarios()}

    @app.get("/api/v1/dashboard/{user_id}", response_model=DashboardSnapshot)
    async def get_dashboard(request: Request, user_id: str = "elder_001") -> DashboardSnapshot:
        user_id = authorize(request, user_id)
        return channel(user_id).get_snapshot(user_id)

    @app.get("/api/v1/weekly-report/{user_id}")
    async def get_weekly_report(request: Request, user_id: str = "elder_001") -> dict[str, Any]:
        user_id = authorize(request, user_id)
        hub_for_user = channel(user_id)
        return {**hub_for_user.get_weekly_report(user_id), "cases": hub_for_user.case_summary(user_id)}

    @app.get("/api/v1/history/{user_id}")
    async def history(request: Request, user_id: str):
        uid = authorize(request, user_id)
        return channel(uid).case_summary(uid)

    @app.post("/api/v1/demo/session")
    async def join_demo(request: Request):
        # Session secrets are generated on the client. Return only a non-secret handle.
        uid = authorize(request, HOME, demo_only=True)
        return {"session_id": uid, "idle_seconds": 7200, **competition.status(uid),
                "snapshot": demo.get_snapshot(uid), "notification": competition.latest(uid)}

    @app.get("/api/v1/demo/notifications")
    async def notifications(request: Request, alert_id: str | None = None):
        uid = authorize(request, HOME, demo_only=True)
        return {**competition.status(uid), "notification": competition.latest(uid, alert_id)}

    @app.post("/api/v1/demo/competition/activate")
    async def activate(request: Request):
        uid = authorize(request, HOME, demo_only=True)
        _enforce_rate(request)
        current = demo._alerts.get(uid)
        pending = uid in demo._starting or bool(current and not current.resolved)
        return await competition.switch(request, uid, True, pending=pending)

    @app.post("/api/v1/demo/competition/deactivate")
    async def deactivate(request: Request):
        uid = authorize(request, HOME, demo_only=True)
        return await competition.switch(request, uid, False, pending=False)

    @app.get("/api/v1/demo/trace/{alert_id}")
    async def demo_trace(request: Request, alert_id: str):
        uid = authorize(request, HOME, demo_only=True)
        entries = [e for e in demo._audit.get(uid, ()) if e["alert_id"] == alert_id]
        if not entries:
            raise HTTPException(404, "Unknown alert")
        return {"alert_id": alert_id, "steps": entries}

    @app.post("/api/v1/demo/interactive/start")
    async def interactive_start(request: Request, accelerated: bool = True) -> EventResponse:
        uid = authorize(request, HOME, demo_only=True)
        current = demo._alerts.get(uid)
        if uid in demo._starting or (current and not current.resolved):
            raise HTTPException(409, "Finish or reset the current demo first")
        if not demo.memory.get_consent(uid).basic_guard:
            raise HTTPException(409, "Basic guard paused")
        _enforce_rate(request, uses_llm=True)
        demo._starting.add(uid)
        try:
            demo._ensure_user(uid)
            event = StandardEvent(user_id=uid, source="interactive_demo", type="morning_check")
            demo.metrics["total_events"] += 1
            result = await demo.morning(event, demo=True, interactive=True, accelerated=accelerated)
            if not result.active_alert or not result.active_alert.interactive:
                raise HTTPException(409, "Alert changed")
            result.interaction = demo.interaction(uid)
            result.interaction.interaction_state = "greeting"
            return result
        finally:
            demo._starting.discard(uid)

    @app.post("/api/v1/events", response_model=EventResponse)
    async def ingest_event(
        request: Request,
        req: EventIngestRequest,
    ) -> EventResponse:
        # Compatibility with already-installed sim bridges. Never map unsigned samples
        # to a family or paired demo, even if the caller labels them as hardware.
        if (
            cfg.mode == "sim"
            and not cfg.api_token
            and req.user_id == HOME
            and req.type == "power"
            and req.source == "ha.smart_plug"
            and "X-BaiJiaAn-Token" not in request.headers
            and "X-BaiJiaAn-Demo" not in request.headers
        ):
            req.user_id = legacy_plug
            req.payload["is_real_hardware"] = False
        else:
            req.user_id = authorize(request, req.user_id)
        if req.user_id == HOME and "simulated_voice_reply" in req.payload:
            raise HTTPException(403, "Simulation disabled for home")
        # Routine sensor heartbeats & life-safety bypasses do NOT consume LLM quota
        uses_llm = req.type not in (
            "power",
            "door_open",
            "presence",
            "co_alarm",
            "gas_alarm",
            "smoke_alarm",
            "voice_sos",
            "sos_button",
        )
        if not (
            req.user_id == HOME
            and req.type in ("co_alarm", "gas_alarm", "smoke_alarm", "voice_sos", "sos_button")
        ):
            _enforce_rate(request, uses_llm=uses_llm, home=req.user_id == HOME)
        hub_for_event = channel(req.user_id)
        result = await hub_for_event.ingest_event(req.to_standard_event())
        result.interaction = hub_for_event.interaction(req.user_id)
        if req.user_id == legacy_plug:
            result.summary = "未配对插座，仅在隔离区接收。" + result.summary
        return result

    @app.post("/api/v1/scenarios/{scenario_id}/trigger")
    async def trigger_scenario(
        request: Request, scenario_id: str, user_id: str = "elder_001"
    ) -> dict[str, Any]:
        user_id = authorize(request, user_id, demo_only=True)
        active = demo._alerts.get(user_id)
        if user_id in demo._starting or (active and active.interactive and not active.resolved):
            raise HTTPException(409, "Finish or reset the interactive demo first")
        uses_llm = scenario_id not in ("co_emergency_bypass", "mmwave_self_check_fault")
        _enforce_rate(request, uses_llm=uses_llm)
        try:
            result = await demo.trigger_preset_scenario(scenario_id, user_id=user_id)
            return {**result, "interaction": demo.interaction(user_id).model_dump()}
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/v1/alerts/{alert_id}/elder-reply")
    async def elder_reply(
        request: Request,
        alert_id: str,
        req: ElderReplyRequest,
        user_id: str = "elder_001",
    ) -> dict[str, Any]:
        user_id = authorize(request, user_id)
        if user_id == HOME and alert_id == "latest" and not is_distress(req.reply_text):
            raise HTTPException(409, "Specific alert identifier required")
        if user_id != HOME or not is_distress(req.reply_text):
            _enforce_rate(request, uses_llm=not is_distress(req.reply_text), home=user_id == HOME)
        service = channel(user_id)
        result = await service.handle_elder_reply(alert_id, req, user_id=user_id)
        return {**result, "interaction": service.interaction(user_id).model_dump()}

    @app.post("/api/v1/alerts/{alert_id}/child-action")
    async def child_action(
        request: Request, alert_id: str, req: ChildActionRequest, user_id: str = "elder_001"
    ) -> dict[str, Any]:
        user_id = authorize(request, user_id)
        if user_id == HOME and alert_id == "latest":
            raise HTTPException(409, "Specific alert identifier required")
        if user_id != HOME:
            _enforce_rate(request)
        service = channel(user_id)
        result = await service.handle_child_action(alert_id, req, user_id=user_id)
        return {**result, "interaction": service.interaction(user_id).model_dump()}

    @app.post("/api/v1/demo/reset")
    async def reset_demo(request: Request, user_id: str = "elder_001") -> dict[str, Any]:
        user_id = authorize(request, user_id, demo_only=True)
        if user_id in demo._starting:
            raise HTTPException(409, "Start in progress")
        result = demo.reset_demo_state(user_id=user_id)
        if result["ok"]:
            competition.clear(user_id)
            await ws_manager.broadcast(user_id, {"kind": "reset", "data": demo.get_snapshot(user_id).model_dump()})
        return result

    @app.get("/api/v1/memory/{user_id}", response_model=list[MemoryItem])
    async def list_memories(request: Request, user_id: str = "elder_001") -> list[MemoryItem]:
        user_id = authorize(request, user_id)
        return channel(user_id).memory.list_memories(user_id)

    @app.delete("/api/v1/memory/{user_id}/{mem_id}")
    async def delete_memory(request: Request, user_id: str, mem_id: str) -> dict[str, Any]:
        user_id = authorize(request, user_id)
        deleted = channel(user_id).memory.delete_memory(user_id, mem_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Memory item not found")
        return {"ok": True, "deleted_mem_id": mem_id}

    @app.patch("/api/v1/consent/{user_id}", response_model=ConsentConfig)
    async def update_consent(request: Request, user_id: str, req: ConsentUpdateRequest) -> ConsentConfig:
        user_id = authorize(request, user_id)
        if req.ai_greeting is False:
            channel(user_id)._weekly_brief.pop(user_id, None)
        return channel(user_id).memory.update_consent(
            user_id=user_id,
            basic_guard=req.basic_guard,
            money_guard=req.money_guard,
            ai_greeting=req.ai_greeting,
            child_share_summary_only=req.child_share_summary_only,
        )

    @app.get("/api/v1/metrics")
    async def get_metrics() -> dict[str, Any]:
        return {
            **demo.get_metrics(),
            "quota": quota_guard.snapshot(),
            "verification_suppressed": silent.suppressed,
        }

    @app.websocket("/ws/events/{user_id}")
    async def websocket_events(ws: WebSocket, user_id: str = "elder_001") -> None:
        if not permitted_origin(ws.headers.get("origin"), ws.headers.get("host", "")):
            await ws.close(code=1008)
            return
        try:
            key = None
            browser = "bja.demo.v1" in ws.scope.get("subprotocols", [])
            if browser:
                await ws.accept(subprotocol="bja.demo.v1")
                key = await asyncio.wait_for(ws.receive_text(), timeout=5)
            user_id = authorize(ws, user_id, demo_key=key)
            if not browser:
                await ws.accept()
            await ws_manager.connect(user_id, ws)
            await ws.send_json(
                {"kind": "snapshot", "data": channel(user_id).get_snapshot(user_id).model_dump(),
                 **({"notification": competition.latest(user_id), **competition.status(user_id)}
                    if user_id != HOME else {})}
            )
            while True:
                await ws.receive_text()
        except (TimeoutError, HTTPException, KeyError):
            await ws.close(code=1008)
        except WebSocketDisconnect:
            pass
        finally:
            ws_manager.disconnect(user_id, ws)

    mount_frontend(app)
    return app


app = create_app()


def run_dev_server() -> None:
    import uvicorn

    uvicorn.run("baijiaan.api.app:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    run_dev_server()
