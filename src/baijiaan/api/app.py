"""FastAPI backend for BaiJiaAn aligned 1:1 with docs/api_contract_v1.md."""
from __future__ import annotations

from typing import Any, Optional

import openjiuwen
from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from baijiaan.adapters.feishu import FeishuNotifier
from baijiaan.agents.guardian_agents import BaiJiaAnAgentBrain
from baijiaan.config import Settings, get_settings
from baijiaan.hub.event_hub import BaiJiaAnEventHub
from baijiaan.memory.store import BaiJiaAnMemoryStore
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
        await ws.accept()
        self._connections.setdefault(user_id, set()).add(ws)

    def disconnect(self, user_id: str, ws: WebSocket) -> None:
        conns = self._connections.get(user_id)
        if conns and ws in conns:
            conns.remove(ws)

    async def broadcast(self, user_id: str, message: dict[str, Any]) -> None:
        conns = list(self._connections.get(user_id, ()))
        for ws in conns:
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect(user_id, ws)


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    cfg = settings or get_settings()
    ws_manager = WebSocketManager()
    memory_store = BaiJiaAnMemoryStore(cfg.db_path)
    agent_brain = BaiJiaAnAgentBrain(cfg)
    feishu = FeishuNotifier(cfg.feishu_webhook_url)
    hub = BaiJiaAnEventHub(
        memory_store=memory_store,
        agent_brain=agent_brain,
        on_broadcast=ws_manager.broadcast,
        on_notify_child=feishu.notify,
    )

    app = FastAPI(
        title="百家安（BaiJiaAn）智能体后端服务",
        description="基于 openJiuwen 0.1.21 生态构建的无摄像头多信号居家守护多智能体 API（支持三城分布式硬件与双模式演示）",
        version="0.1.0",
    )

    # Enable CORS for 3-city cross-origin frontend development & online judge demo
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _verify_token(token: Optional[str]) -> None:
        if cfg.api_token and token != cfg.api_token:
            raise HTTPException(status_code=401, detail="Invalid X-BaiJiaAn-Token")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "baijiaan-agent",
            "openjiuwen_version": openjiuwen.__version__,
            "llm_configured": cfg.has_real_llm_key,
            "llm_model": cfg.llm_model_name,
            "llm_fast_model": cfg.llm_fast_model_name,
            "mode": cfg.mode,
        }

    @app.get("/api/v1/dashboard/{user_id}", response_model=DashboardSnapshot)
    async def get_dashboard(user_id: str = "elder_001") -> DashboardSnapshot:
        return hub.get_snapshot(user_id)

    @app.post("/api/v1/events", response_model=EventResponse)
    async def ingest_event(
        req: EventIngestRequest,
        x_baijiaan_token: Optional[str] = Header(default=None),
    ) -> EventResponse:
        _verify_token(x_baijiaan_token)
        return await hub.ingest_event(req.to_standard_event())

    @app.post("/api/v1/scenarios/{scenario_id}/trigger")
    async def trigger_scenario(scenario_id: str, user_id: str = "elder_001") -> dict[str, Any]:
        try:
            return await hub.trigger_preset_scenario(scenario_id, user_id=user_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/v1/alerts/{alert_id}/elder-reply")
    async def elder_reply(alert_id: str, req: ElderReplyRequest, user_id: str = "elder_001") -> dict[str, Any]:
        return await hub.handle_elder_reply(alert_id, req, user_id=user_id)

    @app.post("/api/v1/alerts/{alert_id}/child-action")
    async def child_action(alert_id: str, req: ChildActionRequest, user_id: str = "elder_001") -> dict[str, Any]:
        return await hub.handle_child_action(alert_id, req, user_id=user_id)

    @app.get("/api/v1/memory/{user_id}", response_model=list[MemoryItem])
    async def list_memories(user_id: str = "elder_001") -> list[MemoryItem]:
        return memory_store.list_memories(user_id)

    @app.delete("/api/v1/memory/{user_id}/{mem_id}")
    async def delete_memory(user_id: str, mem_id: str) -> dict[str, Any]:
        deleted = memory_store.delete_memory(user_id, mem_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Memory item not found")
        return {"ok": True, "deleted_mem_id": mem_id}

    @app.patch("/api/v1/consent/{user_id}", response_model=ConsentConfig)
    async def update_consent(user_id: str, req: ConsentUpdateRequest) -> ConsentConfig:
        return memory_store.update_consent(
            user_id=user_id,
            basic_guard=req.basic_guard,
            money_guard=req.money_guard,
            ai_greeting=req.ai_greeting,
            child_share_summary_only=req.child_share_summary_only,
        )

    @app.get("/api/v1/metrics")
    async def get_metrics() -> dict[str, Any]:
        return hub.get_metrics()

    @app.websocket("/ws/events/{user_id}")
    async def websocket_events(ws: WebSocket, user_id: str = "elder_001") -> None:
        await ws_manager.connect(user_id, ws)
        try:
            await ws.send_json({"kind": "snapshot", "data": hub.get_snapshot(user_id).model_dump()})
            while True:
                await ws.receive_text()
        except WebSocketDisconnect:
            ws_manager.disconnect(user_id, ws)

    return app


app = create_app()


def run_dev_server() -> None:
    import uvicorn

    uvicorn.run("baijiaan.api.app:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    run_dev_server()
