# ODIN Agent Runtime (OAR)

Every agent in ODIN extends `OdinAgent` from `core/runtime/odin_runtime/agent.py`.

---

## Class Interface

```python
class OdinAgent(ABC):
    # Constructor
    def __init__(self, identity, bus, graph, registry=None, config=None)

    # REQUIRED — implement this in every agent
    async def on_task(self, task: AgentTask) -> AgentResult: ...

    # OPTIONAL lifecycle hooks
    async def on_start(self) -> None: ...        # called after bus connects
    async def on_stop(self) -> None: ...         # called before disconnect
    async def on_error(self, task, error) -> AgentResult: ...  # default: log + return failed result

    # Bus helpers
    async def emit(self, topic: str, payload: dict) -> None
    async def watch(self, topic: str, handler: Callable) -> None
    async def request(self, topic: str, payload: dict, timeout: float) -> dict

    # SGG helpers
    async def read_goals(self, filters: dict) -> list[dict]
    async def write_goal(self, goal: dict) -> str
    async def write_constraint(self, constraint: dict) -> str

    # Contract
    def contract(self) -> AgentContract: ...     # override to declare I/O
    async def declare_contract(self) -> None

    # Lifecycle
    async def start(self) -> None                # connect, declare contract, subscribe
    async def stop(self) -> None                 # unsubscribe, disconnect
    async def run_forever(self) -> None          # start() + block until cancelled
```

---

## Domain Types

### AgentTask
```python
class AgentTask(BaseModel):
    id: str               # UUID, auto-generated
    type: str             # e.g. "harvest.extract_goals"
    payload: dict         # task-specific data
    origin_sgg_node: str  # SGG Goal node that triggered this (optional)
    priority: TaskPriority  # low | normal | high | critical
    created_at: datetime
    timeout_seconds: int  # default: 300
```

### AgentResult
```python
class AgentResult(BaseModel):
    task_id: str
    agent_id: str
    success: bool
    data: dict                          # task-specific output
    error: str | None                   # error message if success=False
    sgg_mutations: list[dict]           # what was written to the SGG
    downstream_tasks: list[AgentTask]   # auto-dispatched after result
    completed_at: datetime
    duration_ms: float
```

### AgentContract
```python
class AgentContract(BaseModel):
    agent_id: str
    agent_type: str
    version: str                  # "1.0.0"
    consumes: list[str]           # NATS topic patterns this agent subscribes to
    produces: list[str]           # NATS topic patterns this agent publishes to
    sgg_reads: list[str]          # Neo4j node labels it reads
    sgg_writes: list[str]         # Neo4j node labels it writes
    description: str
```

---

## Minimal Agent Example

```python
from odin_runtime.agent import OdinAgent
from odin_runtime.types import AgentContract, AgentIdentity, AgentResult, AgentTask

class GreeterAgent(OdinAgent):
    """A minimal agent that logs a greeting for every task."""

    def contract(self) -> AgentContract:
        return AgentContract(
            agent_id=self.identity.id,
            agent_type="greeter",
            consumes=["odin.tasks.greeter.>"],
            produces=["odin.results.greeter"],
            sgg_reads=[],
            sgg_writes=[],
            description="Greets things.",
        )

    async def on_task(self, task: AgentTask) -> AgentResult:
        name = task.payload.get("name", "World")
        return AgentResult(
            task_id=task.id,
            agent_id=self.identity.id,
            success=True,
            data={"greeting": f"Hello, {name}!"},
        )
```

Running it:
```python
import asyncio
from odin_bus.client import NatsBus
from odin_graph.client import SGGClient
from odin_runtime.types import AgentIdentity

async def main():
    bus = NatsBus()
    graph = SGGClient("bolt://localhost:7687", "neo4j", "odin_secret")
    await bus.connect()
    await graph.connect()

    identity = AgentIdentity(
        spiffe_id="spiffe://odin.local/agent/greeter-01",
        agent_type="greeter",
        layer=1,
    )
    agent = GreeterAgent(identity=identity, bus=bus, graph=graph)
    await agent.run_forever()

asyncio.run(main())
```

---

## Automatic Behaviours

| Behaviour | When |
|---|---|
| Contract declared to SIR | On every `agent.start()` |
| Task subscribed | On `start()` — topic: `odin.tasks.{agent_type}.>` |
| Result published | After every `on_task()` — topic: `odin.results.{agent_type}` |
| Downstream tasks dispatched | If `AgentResult.downstream_tasks` is non-empty |
| OTel span created | Wraps every `on_task()` call |
| Status set to RUNNING | Before `on_task()` |
| Status returned to IDLE | After `on_task()` completes or raises |
| Error handled | If `on_task()` raises — calls `on_error()` |

---

## OpenTelemetry Integration

Every task execution is wrapped in an OTel span:
```
Span: "{agent_type}.task"
Attributes:
  task.id = "uuid"
  task.type = "harvest.extract_goals"
  agent.id = "uuid"
  agent.type = "harvest"
  agent.layer = 1
```

Configure the OTel exporter endpoint via:
```
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
```
