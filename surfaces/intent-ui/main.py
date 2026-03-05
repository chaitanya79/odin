"""
ODIN Intent Surface — FastAPI server

The front door of the ODIN pipeline. Accepts human intent via REST + WebSocket
and orchestrates the full Layer 1 agent chain:

  POST /api/intent         → submit text intent → triggers Harvest Agent
  POST /api/intent/answer  → submit clarification answers → Ambiguity Resolver
  GET  /api/sgg            → return current Semantic Goal Graph
  WS   /ws/pipeline        → stream live agent events to the browser
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
import litellm
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

load_dotenv()

# Core imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../core/bus"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../core/graph"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../agents/intent/harvest"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../agents/intent/ambiguity"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../agents/intent/persona"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../agents/intent/constraint"))

from odin_bus.client import NatsBus
from odin_graph.client import SGGClient
from odin_runtime.types import AgentIdentity, AgentTask
from harvest_agent.agent import HarvestAgent
from ambiguity_agent.agent import AmbiguityResolverAgent
from persona_agent.agent import PersonaModelerAgent
from constraint_agent.agent import ConstraintExtractorAgent

logger = structlog.get_logger("odin.surface")

# ---- Global LLM Usage Tracker ------------------------------------------
llm_usage = {
    "total_requests": 0,
    "successful_requests": 0,
    "failed_requests": 0,
    "total_prompt_tokens": 0,
    "total_completion_tokens": 0,
    "total_tokens": 0,
    "by_agent": {},  # {agent_type: {requests, tokens}}
    "model": "",
}

def _llm_success_callback(kwargs, completion_response, start_time, end_time):
    """litellm callback — fires after every successful LLM call."""
    usage = getattr(completion_response, "usage", None)
    if usage:
        llm_usage["total_requests"] += 1
        llm_usage["successful_requests"] += 1
        llm_usage["total_prompt_tokens"] += getattr(usage, "prompt_tokens", 0) or 0
        llm_usage["total_completion_tokens"] += getattr(usage, "completion_tokens", 0) or 0
        llm_usage["total_tokens"] += getattr(usage, "total_tokens", 0) or 0
        llm_usage["model"] = kwargs.get("model", "")

def _llm_failure_callback(kwargs, completion_response, start_time, end_time):
    """litellm callback — fires after every failed LLM call."""
    llm_usage["total_requests"] += 1
    llm_usage["failed_requests"] += 1
    llm_usage["model"] = kwargs.get("model", "")

litellm.success_callback = [_llm_success_callback]
litellm.failure_callback = [_llm_failure_callback]

# ---- Global state (single-process dev mode) ----------------------------
bus: NatsBus | None = None
graph: SGGClient | None = None
active_connections: list[WebSocket] = []


def make_identity(agent_type: str, layer: int) -> AgentIdentity:
    return AgentIdentity(
        spiffe_id=f"spiffe://odin.local/agent/{agent_type}-01",
        agent_type=agent_type,
        layer=layer,
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    global bus, graph
    logger.info("starting_odin_surface")

    bus = NatsBus(os.getenv("NATS_URL", "nats://localhost:4222"))
    graph = SGGClient(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        os.getenv("NEO4J_USER", "neo4j"),
        os.getenv("NEO4J_PASSWORD", "odin_secret"),
    )

    await bus.connect()
    await graph.connect()

    # Instantiate all Layer 1 agents
    llm_config = {"model": os.getenv("LITELLM_DEFAULT_MODEL", "gemini/gemini-2.0-flash")}
    agents = [
        HarvestAgent(make_identity("harvest", 1), bus, graph, config=llm_config),
        AmbiguityResolverAgent(make_identity("ambiguity", 1), bus, graph, config=llm_config),
        PersonaModelerAgent(make_identity("persona", 1), bus, graph, config=llm_config),
        ConstraintExtractorAgent(make_identity("constraint", 1), bus, graph, config=llm_config),
    ]

    # Start all agents concurrently
    agent_tasks = [asyncio.create_task(agent.start()) for agent in agents]

    # Subscribe to all agent results → broadcast to WebSocket clients
    async def broadcast(payload: dict) -> None:
        dead = []
        for ws in active_connections:
            try:
                await ws.send_text(json.dumps(payload))
            except Exception:
                dead.append(ws)
        for d in dead:
            active_connections.remove(d)

    # Wrap broadcast: also push usage stats whenever a result comes in
    async def broadcast_with_usage(payload: dict) -> None:
        await broadcast(payload)
        # Piggyback usage stats on every agent result
        if "agent_id" in payload:
            await broadcast({"type": "llm_usage", "usage": dict(llm_usage)})

    await bus.subscribe("odin.results.>", broadcast_with_usage)
    await bus.subscribe("odin.events.>", broadcast)

    logger.info("odin_surface_ready", agents=len(agents))
    yield

    # Shutdown
    for t in agent_tasks:
        t.cancel()
    await graph.close()
    await bus.disconnect()


app = FastAPI(title="ODIN Intent Surface", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ---- Request Models ----------------------------------------------------

class IntentRequest(BaseModel):
    text: str
    session_id: str | None = None


class ClarificationAnswer(BaseModel):
    session_id: str
    answers: list[dict]   # [{"goal_id": "...", "answer": "..."}]


# ---- REST Endpoints ----------------------------------------------------

@app.post("/api/intent")
async def submit_intent(req: IntentRequest) -> dict:
    """Step 1: Submit free-form intent text. Triggers Harvest → Ambiguity pipeline."""
    session_id = req.session_id or str(uuid.uuid4())

    # Dispatch harvest task
    harvest_task = AgentTask(
        type="harvest.extract_goals",
        payload={"text": req.text, "session_id": session_id},
    )
    await bus.publish(f"odin.tasks.harvest.{harvest_task.type}", harvest_task.model_dump(mode="json"))

    return {"session_id": session_id, "status": "processing",
            "message": "Intent received. Harvest agent is running — Ambiguity will chain automatically."}


@app.post("/api/intent/answer")
async def submit_answers(req: ClarificationAnswer) -> dict:
    """Step 2: Answer clarifying questions from the Ambiguity Resolver."""
    resolve_task = AgentTask(
        type="ambiguity.resolve",
        payload={"answers": req.answers, "session_id": req.session_id},
    )
    await bus.publish(f"odin.tasks.ambiguity.{resolve_task.type}", resolve_task.model_dump(mode="json"))
    return {"status": "processing", "message": "Answers submitted. Re-validating goals."}


@app.post("/api/intent/finalize")
async def finalize_intent() -> dict:
    """Step 3: Trigger Persona + Constraint agents to complete Layer 1."""
    persona_task = AgentTask(type="persona.model", payload={})
    await bus.publish(f"odin.tasks.persona.{persona_task.type}", persona_task.model_dump(mode="json"))

    constraint_task = AgentTask(type="constraint.extract", payload={})
    await bus.publish(f"odin.tasks.constraint.{constraint_task.type}", constraint_task.model_dump(mode="json"))

    return {"status": "processing", "message": "Modeling personas and extracting constraints."}


@app.get("/api/sgg")
async def get_sgg() -> dict:
    """Return the current state of the Semantic Goal Graph."""
    goals = await graph.find_nodes("Goal", {})
    constraints = await graph.find_nodes("Constraint", {})
    personas = await graph.find_nodes("Persona", {})
    return {
        "goals": goals,
        "constraints": constraints,
        "personas": personas,
        "summary": {
            "goal_count": len(goals),
            "constraint_count": len(constraints),
            "persona_count": len(personas),
            "validated_goals": sum(1 for g in goals if g.get("status") == "validated"),
        }
    }


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "layer": 1, "phase": "Intent Crystallization"}


@app.get("/api/usage")
async def get_usage() -> dict:
    """Return live LLM token and request usage stats."""
    return dict(llm_usage)


@app.post("/api/usage/reset")
async def reset_usage() -> dict:
    """Reset all LLM usage counters — called at the start of each session."""
    for key in llm_usage:
        if isinstance(llm_usage[key], int):
            llm_usage[key] = 0
        elif isinstance(llm_usage[key], dict):
            llm_usage[key] = {}
        elif isinstance(llm_usage[key], str):
            llm_usage[key] = ""
    return {"status": "reset", "usage": dict(llm_usage)}


@app.post("/api/session/reset")
async def reset_session() -> dict:
    """Full session reset: wipe Neo4j graph, purge NATS queues, zero usage counters."""
    errors = []

    # 1. Wipe Neo4j graph
    try:
        async with graph._driver.session() as s:  # type: ignore[union-attr]
            await s.run("MATCH (n) DETACH DELETE n")
        logger.info("session_reset_graph_wiped")
    except Exception as e:
        errors.append(f"graph: {e}")

    # 2. Purge NATS JetStream streams (drain pending messages)
    try:
        js = bus._js  # type: ignore[union-attr]
        for stream_name in ["ODIN_TASKS", "ODIN_RESULTS", "ODIN_EVENTS"]:
            try:
                await js.purge_stream(stream_name)
            except Exception:
                pass  # stream may already be empty
        logger.info("session_reset_nats_purged")
    except Exception as e:
        errors.append(f"nats: {e}")

    # 3. Reset usage counters
    for key in llm_usage:
        if isinstance(llm_usage[key], int):
            llm_usage[key] = 0
        elif isinstance(llm_usage[key], dict):
            llm_usage[key] = {}
        elif isinstance(llm_usage[key], str):
            llm_usage[key] = ""

    # 4. Broadcast reset event to all connected UI clients
    dead = []
    for ws in active_connections:
        try:
            await ws.send_text(json.dumps({"type": "session_reset"}))
        except Exception:
            dead.append(ws)
    for d in dead:
        active_connections.remove(d)

    logger.info("session_reset_complete", errors=errors)
    return {"status": "ok", "errors": errors}


# ---- WebSocket ---------------------------------------------------------

@app.websocket("/ws/pipeline")
async def pipeline_ws(websocket: WebSocket) -> None:
    """Stream live agent events to the Intent Surface UI."""
    await websocket.accept()
    active_connections.append(websocket)
    await websocket.send_text(json.dumps({"type": "connected", "message": "ODIN pipeline stream active"}))
    try:
        while True:
            await websocket.receive_text()   # keep alive
    except WebSocketDisconnect:
        active_connections.remove(websocket)


# ---- Static files ------------------------------------------------------
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")

@app.get("/")
async def serve_ui() -> FileResponse:
    return FileResponse(os.path.join(os.path.dirname(__file__), "static", "index.html"))
