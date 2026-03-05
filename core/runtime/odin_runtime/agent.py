"""
ODIN Agent Runtime (OAR) — Base Agent Class

Every agent in ODIN extends OdinAgent. This provides:
- Lifecycle management (start, stop, health)
- NATS bus integration (emit, watch, request)
- SGG interaction hooks
- OpenTelemetry tracing
- Structured logging
- Contract declaration
"""
from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from typing import Any, Callable, Awaitable

import structlog
from opentelemetry import trace

from .types import (
    AgentContract,
    AgentIdentity,
    AgentResult,
    AgentStatus,
    AgentTask,
)

logger = structlog.get_logger(__name__)
tracer = trace.get_tracer("odin.runtime")


class OdinAgent(ABC):
    """
    Base class for all ODIN agents.

    Usage:
        class HarvestAgent(OdinAgent):
            async def on_task(self, task: AgentTask) -> AgentResult:
                # extract goals from task.payload["text"]
                ...

        agent = HarvestAgent(identity=..., bus=..., graph=...)
        await agent.start()
    """

    def __init__(
        self,
        identity: AgentIdentity,
        bus: Any,      # odin_bus.NatsBus
        graph: Any,    # odin_graph.SGGClient
        registry: Any = None,  # odin_registry.SIRClient
        config: dict[str, Any] | None = None,
    ):
        self.identity = identity
        self.bus = bus
        self.graph = graph
        self.registry = registry
        self.config = config or {}
        self.status = AgentStatus.IDLE
        self._subscriptions: list[Any] = []
        self._log = structlog.get_logger(
            agent_id=identity.id,
            agent_type=identity.agent_type,
            layer=identity.layer,
        )

    # ------------------------------------------------------------------ #
    #  Abstract interface — every agent MUST implement this               #
    # ------------------------------------------------------------------ #

    @abstractmethod
    async def on_task(self, task: AgentTask) -> AgentResult:
        """Process a single task. The core logic of each agent lives here."""
        ...

    # ------------------------------------------------------------------ #
    #  Lifecycle hooks — override as needed                               #
    # ------------------------------------------------------------------ #

    async def on_start(self) -> None:
        """Called once after the agent connects to the bus. Override to set up."""
        pass

    async def on_stop(self) -> None:
        """Called before the agent disconnects. Override to clean up."""
        pass

    async def on_error(self, task: AgentTask, error: Exception) -> AgentResult:
        """Default error handler. Override for custom recovery logic."""
        self._log.error("task_failed", task_id=task.id, error=str(error))
        return AgentResult(
            task_id=task.id,
            agent_id=self.identity.id,
            success=False,
            error=str(error),
        )

    # ------------------------------------------------------------------ #
    #  Bus helpers                                                        #
    # ------------------------------------------------------------------ #

    async def emit(self, topic: str, payload: dict[str, Any]) -> None:
        """Publish a message to a NATS topic."""
        await self.bus.publish(topic, payload)

    async def watch(self, topic: str, handler: Callable[[dict], Awaitable[None]]) -> None:
        """Subscribe to a NATS topic. Messages are routed to handler."""
        sub = await self.bus.subscribe(topic, handler)
        self._subscriptions.append(sub)

    async def request(self, topic: str, payload: dict[str, Any], timeout: float = 30.0) -> dict:
        """Request-reply pattern over NATS."""
        return await self.bus.request(topic, payload, timeout=timeout)

    # ------------------------------------------------------------------ #
    #  SGG helpers                                                        #
    # ------------------------------------------------------------------ #

    async def read_goals(self, filters: dict[str, Any] | None = None) -> list[dict]:
        """Read Goal nodes from the Semantic Goal Graph."""
        return await self.graph.find_nodes("Goal", filters or {})

    async def write_goal(self, goal: dict[str, Any]) -> str:
        """Create or update a Goal node. Returns the node ID."""
        return await self.graph.upsert_node("Goal", goal)

    async def write_constraint(self, constraint: dict[str, Any]) -> str:
        return await self.graph.upsert_node("Constraint", constraint)

    # ------------------------------------------------------------------ #
    #  Contract declaration                                               #
    # ------------------------------------------------------------------ #

    def contract(self) -> AgentContract:
        """
        Declare this agent's I/O contract for the Semantic Interface Registry.
        Override to provide specific topics and node types.
        """
        return AgentContract(
            agent_id=self.identity.id,
            agent_type=self.identity.agent_type,
        )

    async def declare_contract(self) -> None:
        if self.registry:
            await self.registry.declare(self.contract())
            self._log.info("contract_declared", agent_type=self.identity.agent_type)

    # ------------------------------------------------------------------ #
    #  Internal task dispatch                                             #
    # ------------------------------------------------------------------ #

    async def _handle_task(self, raw: dict[str, Any]) -> None:
        num_delivered = raw.pop("_num_delivered", 1)
        task = AgentTask(**raw)
        self.status = AgentStatus.RUNNING
        start = time.monotonic()

        with tracer.start_as_current_span(
            f"{self.identity.agent_type}.task",
            attributes={"task.id": task.id, "task.type": task.type},
        ):
            try:
                result = await self.on_task(task)
                result = result.model_copy(
                    update={"duration_ms": (time.monotonic() - start) * 1000}
                )
                self._log.info(
                    "task_complete",
                    task_id=task.id,
                    success=result.success,
                    duration_ms=round(result.duration_ms, 2),
                )
                # Spawn any downstream tasks the agent requested
                for downstream in result.downstream_tasks:
                    await self.bus.publish(
                        f"odin.tasks.{downstream.type}", downstream.model_dump(mode="json")
                    )
                # Success: Publish result
                await self.bus.publish(
                    f"odin.results.{self.identity.agent_type}", result.model_dump(mode="json")
                )
            except Exception as exc:
                self._log.error("task_error", task_id=task.id, error=str(exc))
                
                # Check if retries are exhausted before publishing final failure
                import os
                max_retries = int(os.getenv("ODIN_MAX_RETRIES", "2"))
                if num_delivered >= max_retries + 1:
                    result = await self.on_error(task, exc)
                    await self.bus.publish(
                        f"odin.results.{self.identity.agent_type}", result.model_dump(mode="json")
                    )
                
                raise  # Re-raise so NATS can retry it or terminate it
            finally:
                self.status = AgentStatus.IDLE



    # ------------------------------------------------------------------ #
    #  Lifecycle                                                          #
    # ------------------------------------------------------------------ #

    async def start(self) -> None:
        self._log.info("agent_starting")
        await self.declare_contract()
        await self.on_start()
        # Subscribe to this agent's task queue
        task_topic = f"odin.tasks.{self.identity.agent_type}.>"
        await self.watch(task_topic, self._handle_task)
        self.status = AgentStatus.IDLE
        self._log.info("agent_ready", topic=task_topic)

    async def stop(self) -> None:
        self._log.info("agent_stopping")
        await self.on_stop()
        for sub in self._subscriptions:
            await sub.unsubscribe()
        self.status = AgentStatus.STOPPED
        self._log.info("agent_stopped")

    async def run_forever(self) -> None:
        """Convenience: start and block until cancelled."""
        await self.start()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            await self.stop()

    def __repr__(self) -> str:
        return (
            f"<OdinAgent type={self.identity.agent_type!r} "
            f"id={self.identity.id!r} status={self.status}>"
        )
