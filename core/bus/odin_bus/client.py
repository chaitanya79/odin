"""
ODIN Bus — NATS JetStream wrapper

Provides typed publish/subscribe/request over NATS with:
- Automatic JSON serialization
- JetStream persistence for task queues
- Health check
"""
from __future__ import annotations

import json
import os
from typing import Any, Callable, Awaitable

import nats
import nats.js
import structlog
from nats.aio.client import Client as NATSClient
from nats.js.api import StreamConfig

logger = structlog.get_logger(__name__)

# JetStream streams for durable task queues (survives restarts)
ODIN_STREAMS = [
    StreamConfig(name="ODIN_TASKS",   subjects=["odin.tasks.>"]),
    StreamConfig(name="ODIN_RESULTS", subjects=["odin.results.>"]),
    StreamConfig(name="ODIN_EVENTS",  subjects=["odin.events.>"]),
]


class NatsBus:
    """
    Central message bus for all inter-agent communication.

    Usage:
        bus = NatsBus("nats://localhost:4222")
        await bus.connect()
        await bus.publish("odin.tasks.harvest.extract_goals", {"text": "..."})
        await bus.subscribe("odin.results.harvest", my_handler)
    """

    def __init__(self, url: str = "nats://localhost:4222"):
        self._url = url
        self._nc: NATSClient | None = None
        self._js: nats.js.JetStreamContext | None = None
        self._log = structlog.get_logger("odin.bus")

    @property
    def js(self) -> nats.js.JetStreamContext:
        assert self._js is not None, "Bus not connected. Call await bus.connect() first."
        return self._js

    async def connect(self) -> None:
        self._nc = await nats.connect(
            self._url,
            error_cb=self._on_error,
            disconnected_cb=self._on_disconnect,
            reconnected_cb=self._on_reconnect,
        )
        self._js = self._nc.jetstream()
        await self._ensure_streams()
        self._log.info("bus_connected", url=self._url)

    async def _ensure_streams(self) -> None:
        """Create JetStream streams if they don't exist."""
        jsm = self._nc.jsm()  # type: ignore[union-attr]
        for cfg in ODIN_STREAMS:
            try:
                await jsm.find_stream(cfg.name)
            except Exception:
                await jsm.add_stream(cfg)
                self._log.info("stream_created", name=cfg.name)

    async def publish(self, topic: str, payload: dict[str, Any]) -> None:
        """Publish a JSON payload to a NATS topic."""
        data = json.dumps(payload).encode()
        await self.js.publish(topic, data)

    async def subscribe(
        self,
        topic: str,
        handler: Callable[[dict[str, Any]], Awaitable[None]],
        queue: str | None = None,
    ) -> Any:
        """
        Subscribe to a topic. Handler receives deserialized dict payload.
        Uses JetStream push consumers for durability.
        """
        async def _cb(msg: Any) -> None:
            try:
                data = json.loads(msg.data.decode())
                
                # Expose JetStream delivery metadata so agent logic can check retries
                meta = getattr(msg, "metadata", None)
                data["_num_delivered"] = getattr(meta, "num_delivered", 1) if meta else 1
                
                await handler(data)
                await msg.ack()
            except Exception as exc:
                self._log.error("handler_error", topic=topic, error=str(exc))
                # Guardrail: Prevent infinite retry loop (Poison Message)
                meta = getattr(msg, "metadata", None)
                num_delivered = getattr(meta, "num_delivered", 1) if meta else 1
                max_retries = int(os.getenv("ODIN_MAX_RETRIES", "2"))
                if num_delivered >= max_retries + 1:
                    self._log.error("max_retries_exceeded", topic=topic, num_delivered=num_delivered)
                    await msg.term()  # Permanently terminate to prevent infinite loops
                else:
                    await msg.nak(delay=2.0)  # Add brief delay before retry

        sub = await self.js.subscribe(topic, cb=_cb, queue=queue or "")
        self._log.info("subscribed", topic=topic)
        return sub

    async def request(
        self, topic: str, payload: dict[str, Any], timeout: float = 30.0
    ) -> dict[str, Any]:
        """Request-reply: publish and await a response."""
        assert self._nc is not None
        data = json.dumps(payload).encode()
        resp = await self._nc.request(topic, data, timeout=timeout)
        return json.loads(resp.data.decode())

    async def disconnect(self) -> None:
        if self._nc:
            await self._nc.close()
            self._log.info("bus_disconnected")

    async def health(self) -> bool:
        return self._nc is not None and self._nc.is_connected

    async def _on_error(self, exc: Exception) -> None:
        self._log.error("nats_error", error=str(exc))

    async def _on_disconnect(self) -> None:
        self._log.warning("nats_disconnected")

    async def _on_reconnect(self) -> None:
        self._log.info("nats_reconnected")
