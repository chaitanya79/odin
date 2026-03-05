# Phase 0 — Foundation

**Status:** ✅ Complete
**Timeline:** Weeks 1–4

---

## Objective

Stand up the infrastructure and runtime that every ODIN agent will run on. No business logic — just the pipes. By the end of Phase 0, you can register an agent, give it an identity, connect it to the bus, and have it process typed tasks from the graph.

---

## What Was Built

### 1. ODIN Agent Runtime (OAR)
**Location:** `core/runtime/odin_runtime/`

The abstract base class every agent in ODIN extends. Provides out-of-the-box:

| Capability | How |
|---|---|
| Task processing | `on_task(task) → result` abstract method |
| Bus integration | `emit()`, `watch()`, `request()` helpers |
| SGG access | `read_goals()`, `write_goal()`, `write_constraint()` helpers |
| Contract declaration | `contract()` → published to Semantic Interface Registry |
| OpenTelemetry tracing | Every task is automatically wrapped in a span |
| Structured logging | `structlog` with agent_id, agent_type, layer as context |
| Error handling | `on_error()` with override support for recovery logic |
| Downstream chaining | `AgentResult.downstream_tasks` auto-dispatched to bus |

**Key file:** [`core/runtime/odin_runtime/agent.py`](../core/runtime/odin_runtime/agent.py)

```python
class OdinAgent(ABC):
    @abstractmethod
    async def on_task(self, task: AgentTask) -> AgentResult: ...

    async def on_start(self) -> None: ...   # override to set up
    async def on_stop(self) -> None: ...    # override to clean up
    async def on_error(self, task, error) -> AgentResult: ...  # override to recover

    async def emit(self, topic: str, payload: dict) -> None: ...
    async def watch(self, topic: str, handler: Callable) -> None: ...
    async def read_goals(self, filters: dict) -> list[dict]: ...
    async def write_goal(self, goal: dict) -> str: ...
```

### 2. Core Domain Types
**Location:** `core/runtime/odin_runtime/types.py`

| Type | Purpose |
|---|---|
| `AgentTask` | A typed unit of work dispatched via NATS. Carries `type`, `payload`, `origin_sgg_node`, `priority`, and `timeout_seconds`. |
| `AgentResult` | Output of `on_task`. Carries `success`, `data`, `error`, `sgg_mutations`, and `downstream_tasks`. |
| `AgentContract` | Declared I/O: what topics the agent consumes/produces, what SGG node types it reads/writes. |
| `AgentIdentity` | Cryptographic SPIFFE identity + agent type + layer number + scope list. |

### 3. NATS JetStream Bus
**Location:** `core/bus/odin_bus/client.py`

All inter-agent communication flows through NATS JetStream. Three durable streams are created on startup:

| Stream | Subjects | Purpose |
|---|---|---|
| `ODIN_TASKS` | `odin.tasks.>` | Task dispatch queue (durable, at-least-once) |
| `ODIN_RESULTS` | `odin.results.>` | Result broadcast (listened by Oracle Loop, dashboards) |
| `ODIN_EVENTS` | `odin.events.>` | System events (SGG updated, layer complete, etc.) |

Topic naming convention:
```
odin.tasks.{agent_type}.{task_type}   # dispatch
odin.results.{agent_type}             # result broadcast
odin.events.{namespace}.{event}       # system events
```

### 4. Neo4j Semantic Goal Graph (SGG)
**Location:** `core/graph/odin_graph/client.py`

Graph schema:

**Node types:**
| Node | Key Properties |
|---|---|
| `Goal` | `id`, `text`, `priority`, `confidence`, `persona`, `status`, `sgg_version` |
| `Constraint` | `id`, `type`, `expression`, `hard`, `goal_id`, `source`, `rationale` |
| `Persona` | `id`, `name`, `description`, `use_cases` |
| `SGGCommit` | `id`, `author`, `message`, `timestamp`, `goal_count` |

**Edge types:**
| Edge | From → To | Meaning |
|---|---|---|
| `HAS_CONSTRAINT` | Goal → Constraint | Goal has this requirement |
| `CONFLICTS_WITH` | Goal → Goal | Goals cannot both be satisfied |
| `ASSOCIATED_WITH` | Persona → Goal | Persona uses this feature |
| `DEPENDS_ON` | Goal → Goal | Goal requires another goal |

**Semantic Version Control:** `SGGClient.commit_sgg()` snapshots the current goal state as an `SGGCommit` node — the equivalent of `git commit`, but for intent not code.

### 5. Infrastructure Stack
**Location:** `docker-compose.yml`

| Service | Image | Port | Role |
|---|---|---|---|
| Neo4j | `neo4j:5.18` | 7474, 7687 | SGG storage |
| NATS | `nats:2.10` | 4222, 8222 | Message bus |
| etcd | `bitnami/etcd:3.5` | 2379 | Semantic Interface Registry |
| Gitea | `gitea/gitea:1.21` | 3000 | Living codebase storage |
| Grafana | `grafana/grafana:10.4` | 3001 | Observability |
| OTel Collector | `otel/opentelemetry-collector-contrib` | 4317, 4318 | Trace/metric ingestion |

---

## Test Suite

Tests are in `core/runtime/tests/test_agent.py`. Run with:

```bash
cd core/runtime
python -m pytest tests/ -v
```

Coverage:
- ✅ Agent initialises with `IDLE` status
- ✅ Task dispatches correctly and result is published to bus
- ✅ Status returns to `IDLE` after task completes
- ✅ Errors are caught and return a failed `AgentResult`
- ✅ Default contract includes agent type and ID

---

## Dependencies Introduced

```toml
# core/runtime/pyproject.toml
nats-py, neo4j, litellm, pydantic, pydantic-settings,
opentelemetry-api, opentelemetry-sdk, opentelemetry-exporter-otlp,
structlog, anyio, python-dotenv
```

---

## Key Design Decisions

**Why NATS JetStream over Kafka?**
Lower operational overhead for single-team deployment. JetStream gives durability, at-least-once delivery, and consumer groups without ZooKeeper/broker complexity.

**Why Neo4j over a relational DB?**
The SGG is fundamentally a graph. Goals have relationships (conflicts, dependencies), personas link to multiple goals, and constraints attach to goals. Traversal queries like "find all constraints linked to goals with priority > 0.8" are natural Cypher, not multi-join SQL.

**Why is code treated as ephemeral?**
The SGG + Architecture Contract contain enough information to regenerate the codebase at any time. Storing code in Gitea is a convenience — not the source of truth. This enables the living codebase pattern in Phase 5.
