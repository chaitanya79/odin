"""
ODIN Runtime — Core Types
AgentTask, AgentResult, AgentContract, AgentStatus
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    WAITING = "waiting"
    ERROR = "error"
    STOPPED = "stopped"


class TaskPriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class AgentTask(BaseModel):
    """A unit of work dispatched to an agent via the NATS bus."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: str                              # e.g. "harvest.extract_goals"
    payload: dict[str, Any] = Field(default_factory=dict)
    origin_sgg_node: str | None = None     # SGG Goal node that triggered this task
    priority: TaskPriority = TaskPriority.NORMAL
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    timeout_seconds: int = 300

    class Config:
        frozen = True


class AgentResult(BaseModel):
    """The outcome of an AgentTask execution."""

    task_id: str
    agent_id: str
    success: bool
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    sgg_mutations: list[dict[str, Any]] = Field(default_factory=list)  # Graph changes
    downstream_tasks: list[AgentTask] = Field(default_factory=list)    # Next tasks to spawn
    completed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    duration_ms: float = 0.0


class AgentContract(BaseModel):
    """Declares what an agent consumes and produces — published to the SIR."""

    agent_id: str
    agent_type: str
    version: str = "1.0.0"
    consumes: list[str] = Field(default_factory=list)   # NATS topic patterns
    produces: list[str] = Field(default_factory=list)   # NATS topic patterns
    sgg_reads: list[str] = Field(default_factory=list)  # Neo4j node types it reads
    sgg_writes: list[str] = Field(default_factory=list) # Neo4j node types it writes
    description: str = ""
    declared_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AgentIdentity(BaseModel):
    """Cryptographic identity of an agent in the zero-trust network."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    spiffe_id: str        # e.g. spiffe://odin.local/agent/harvest-01
    agent_type: str       # e.g. "harvest", "forge", "crucible"
    layer: int            # 1–6 matching the ODIN pipeline layer
    scope: list[str] = Field(default_factory=list)  # Allowed actions
