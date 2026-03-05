# ODIN — Orchestrated Development Intelligence Network

> The world's first fully agentic software development lifecycle.
> Humans provide **intent**. Agents engineer everything else.

---

## Architecture

```
Intent Surface → [Harvest] → [Ambiguity] → SGG
SGG → [Architect] → [Simulation] → Architecture Contract
AC  → [Forge Swarm] → Living Codebase
Code → [Crucible] → [ICC] → Validated Build
Build → [Infra Agent] → [Canary] → Production
Prod → [Oracle Loop] → SGG  (continuous)
```

## Quick Start (Local Dev)

### 1. Start the infrastructure stack

```bash
# Requires Docker + Docker Compose
docker compose up -d

# Services started:
#   Neo4j     → http://localhost:7474  (user: neo4j / odin_secret)
#   NATS      → nats://localhost:4222  (monitoring: http://localhost:8222)
#   etcd      → http://localhost:2379
#   Gitea     → http://localhost:3000
#   Grafana   → http://localhost:3001  (user: admin / odin_secret)
```

### 2. Set up Python environment

```bash
# Requires Python 3.12+ and uv
pip install uv

# Install all packages
uv sync

# Copy and configure environment
cp .env.example .env
# Edit .env and add your LLM API key (GOOGLE_API_KEY or OPENAI_API_KEY)
```

### 3. Run the Harvest Agent (first agent in the pipeline)

```python
import asyncio
from odin_runtime import OdinAgent, AgentIdentity, AgentTask
from odin_bus.client import NatsBus
from odin_graph.client import SGGClient
from harvest_agent.agent import HarvestAgent

async def main():
    bus = NatsBus("nats://localhost:4222")
    await bus.connect()

    graph = SGGClient("bolt://localhost:7687", "neo4j", "odin_secret")
    await graph.connect()

    identity = AgentIdentity(
        spiffe_id="spiffe://odin.local/agent/harvest-01",
        agent_type="harvest",
        layer=1,
    )

    agent = HarvestAgent(identity=identity, bus=bus, graph=graph)
    await agent.run_forever()

asyncio.run(main())
```

### 4. Submit a task (from another terminal or service)

```python
import asyncio
from odin_bus.client import NatsBus
from odin_runtime.types import AgentTask

async def submit():
    bus = NatsBus()
    await bus.connect()
    task = AgentTask(
        type="harvest.extract_goals",
        payload={"text": "I want users to be able to place an order in under 3 taps, and see their order history."}
    )
    await bus.publish(f"odin.tasks.harvest.{task.type}", task.model_dump())

asyncio.run(submit())
```

---

## Monorepo Structure

```
odin/
├── core/
│   ├── runtime/    # OdinAgent base class, types
│   ├── bus/        # NATS JetStream wrapper
│   ├── graph/      # Neo4j SGG client
│   ├── registry/   # Semantic Interface Registry (etcd)
│   └── auth/       # Agent identity (SPIFFE)
│
├── agents/
│   ├── intent/     # Layer 1: Harvest, Ambiguity, Persona, Constraint
│   ├── strategic/  # Layer 2: Architect, Simulation, TechOracle, Dependency
│   ├── forge/      # Layer 3: FeatureForge, ContractBroker, Scribe
│   ├── crucible/   # Layer 4: RedTeam, Fuzzing, Security, Compliance, ICC
│   ├── deployment/ # Layer 5: Infra, Canary, Sentinel, Healer, Chaos, Cost
│   └── oracle/     # Layer 6: Drift, Insight, Evolution, Retrospective
│
├── surfaces/
│   ├── intent-ui/  # Next.js chat UI (Intent Surface)
│   ├── dashboard/  # Operator dashboard
│   └── api-gateway/
│
├── infra/
│   ├── k8s/        # Kubernetes manifests
│   ├── terraform/  # Base cloud infra
│   └── monitoring/ # Grafana + OTel configs
│
├── docs/
├── docker-compose.yml
├── pyproject.toml
└── turbo.json
```

## Build Phases

| Phase | Timeline | Status |
|---|---|---|
| 0 — Foundation (Runtime, Bus, Graph) | Weeks 1–4 | 🟡 In Progress |
| 1 — Intent Layer (Harvest, Ambiguity, Persona, Constraint) | Weeks 5–8 | 🟡 In Progress |
| 2 — Strategic Mind | Weeks 9–12 | ⬜ Planned |
| 3 — The Forge | Weeks 13–20 | ⬜ Planned |
| 4 — The Crucible | Weeks 21–26 | ⬜ Planned |
| 5 — Living Deployment | Weeks 27–32 | ⬜ Planned |
| 6 — Oracle Loop | Weeks 33–38 | ⬜ Planned |
| 7 — Hardening & Launch | Weeks 39–48 | ⬜ Planned |

## Running Tests

```bash
# Core runtime tests
cd core/runtime && python -m pytest tests/ -v

# All tests (from root)
uv run pytest
```

---

*"The best software is the kind you never had to write."*
