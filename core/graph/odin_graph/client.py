"""
ODIN SGG Client — Semantic Goal Graph (Neo4j)

Manages all reads/writes to the graph that serves as ODIN's source of truth.
Nodes: Goal, Constraint, Persona, Architecture, Component
Edges: DEPENDS_ON, CONFLICTS_WITH, SATISFIES, OWNED_BY
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import structlog
from neo4j import AsyncGraphDatabase, AsyncDriver
from pydantic import BaseModel, Field

logger = structlog.get_logger("odin.graph")


# ---- Node models --------------------------------------------------------

class GoalNode(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    text: str
    priority: float = 0.5          # 0.0 – 1.0
    confidence: float = 1.0        # Harvest Agent confidence score
    persona: str | None = None
    status: str = "draft"          # draft | validated | satisfied | violated
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    sgg_version: int = 1


class ConstraintNode(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: str           # latency | cost | security | accessibility | compliance
    expression: str     # e.g. "P99 < 200ms"
    hard: bool = True   # Hard constraint (must satisfy) vs soft (should satisfy)
    goal_id: str | None = None


class PersonaNode(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str
    use_cases: list[str] = Field(default_factory=list)


# ---- SGG Client ---------------------------------------------------------

class SGGClient:
    """
    Semantic Goal Graph client. Wraps Neo4j for all graph operations.

    Every ODIN agent interacts with the system's source of truth through here.
    """

    def __init__(self, uri: str, user: str, password: str):
        self._uri = uri
        self._user = user
        self._password = password
        self._driver: AsyncDriver | None = None
        self._log = structlog.get_logger("odin.graph")

    async def connect(self) -> None:
        self._driver = AsyncGraphDatabase.driver(
            self._uri, auth=(self._user, self._password)
        )
        await self._driver.verify_connectivity()
        await self._ensure_schema()
        self._log.info("graph_connected", uri=self._uri)

    async def _ensure_schema(self) -> None:
        """Create indexes and constraints on first connect."""
        async with self._driver.session() as s:  # type: ignore[union-attr]
            queries = [
                "CREATE CONSTRAINT goal_id IF NOT EXISTS FOR (g:Goal) REQUIRE g.id IS UNIQUE",
                "CREATE CONSTRAINT constraint_id IF NOT EXISTS FOR (c:Constraint) REQUIRE c.id IS UNIQUE",
                "CREATE CONSTRAINT persona_id IF NOT EXISTS FOR (p:Persona) REQUIRE p.id IS UNIQUE",
                "CREATE INDEX goal_status IF NOT EXISTS FOR (g:Goal) ON (g.status)",
                "CREATE INDEX goal_priority IF NOT EXISTS FOR (g:Goal) ON (g.priority)",
            ]
            for q in queries:
                await s.run(q)
        self._log.info("schema_ready")

    # ---- CRUD -----------------------------------------------------------

    async def upsert_node(self, label: str, props: dict[str, Any]) -> str:
        """Create or update a node. Returns its ID."""
        node_id = props.get("id", str(uuid.uuid4()))
        props["id"] = node_id
        async with self._driver.session() as s:  # type: ignore[union-attr]
            await s.run(
                f"MERGE (n:{label} {{id: $id}}) SET n += $props RETURN n",
                id=node_id, props=props,
            )
        return node_id

    async def find_nodes(self, label: str, filters: dict[str, Any]) -> list[dict]:
        """Return nodes matching all filter properties."""
        where = " AND ".join(f"n.{k} = ${k}" for k in filters) if filters else "1=1"
        async with self._driver.session() as s:  # type: ignore[union-attr]
            result = await s.run(
                f"MATCH (n:{label}) WHERE {where} RETURN n", **filters
            )
            records = await result.data()
        return [dict(r["n"]) for r in records]

    async def create_edge(self, from_id: str, to_id: str, rel_type: str, props: dict | None = None) -> None:
        """Create a directed edge between two nodes."""
        async with self._driver.session() as s:  # type: ignore[union-attr]
            await s.run(
                f"""
                MATCH (a {{id: $from_id}})
                MATCH (b {{id: $to_id}})
                MERGE (a)-[r:{rel_type}]->(b)
                SET r += $props
                """,
                from_id=from_id, to_id=to_id, props=props or {},
            )

    # ---- SGG Helpers ----------------------------------------------------

    async def upsert_goal(self, goal: GoalNode) -> str:
        return await self.upsert_node("Goal", goal.model_dump())

    async def upsert_constraint(self, constraint: ConstraintNode) -> str:
        node_id = await self.upsert_node("Constraint", constraint.model_dump())
        if constraint.goal_id:
            await self.create_edge(constraint.goal_id, node_id, "HAS_CONSTRAINT")
        return node_id

    async def get_validated_sgg(self) -> list[dict]:
        """Return all validated, non-conflicting goals for the Strategic Mind."""
        return await self.find_nodes("Goal", {"status": "validated"})

    # ---- Semantic Version Control ---------------------------------------

    async def commit_sgg(self, author: str, message: str) -> str:
        """Snapshot the current SGG as a semantic commit."""
        commit_id = str(uuid.uuid4())
        async with self._driver.session() as s:  # type: ignore[union-attr]
            await s.run(
                """
                MATCH (g:Goal)
                CREATE (c:SGGCommit {
                    id: $commit_id,
                    author: $author,
                    message: $message,
                    timestamp: $ts,
                    goal_count: count(g)
                })
                """,
                commit_id=commit_id,
                author=author,
                message=message,
                ts=datetime.now(timezone.utc).isoformat(),
            )
        self._log.info("sgg_committed", commit_id=commit_id, author=author)
        return commit_id

    async def close(self) -> None:
        if self._driver:
            await self._driver.close()
            self._log.info("graph_disconnected")
