# Phase 3 — The Forge

**Status:** ✅ Complete
**Timeline:** Weeks 13–20
**Depends on:** Phase 2 (`odin.events.strategic.complete` emitted)

---

## Objective

Build the actual codebase — in parallel — from the Architecture Contract. Multiple Feature Forge Agents run simultaneously, each responsible for one goal. No sequential bottleneck. Documentation is generated live as code is written.

**Input:** Architecture Contract (selected blueprint + TechStack from Phase 2)
**Output:** Living Codebase in Gitea, Feature nodes in SGG, Documentation nodes in SGG

---

## Agent Pipeline

```
odin.events.strategic.complete
    │
    ▼
[Contract Broker] ──────────► Reads AC, decomposes into assignments
    │                          Dispatches N parallel forge tasks
    │
    ├──────────────────────────────────────────────┐
    ▼                                              ▼
[Feature Forge(api)]                   [Feature Forge(data)]
    ▼                                              ▼
[Feature Forge(frontend)]              [Feature Forge(infra)]
    │                   (all parallel)             │
    └──────────────────────┬───────────────────────┘
                           │ odin.events.forge.feature_complete (per feature)
                           ▼
                    [Scribe Agent] ──► README + API docs + ADRs (per feature)
                           │
                           ▼ (when all features done)
                    odin.events.forge.complete ──► Crucible (Phase 4)
```

---

## Agents

### Contract Broker Agent
**Location:** `agents/forge/contract_broker/contract_broker_agent/agent.py`

Reads the Architecture Contract and decomposes it into individual forge assignments — one per Goal. Manages the Semantic Interface Registry to prevent interface mismatches.

**Task types:**
| Task | Description |
|---|---|
| `contract_broker.plan` | Decompose AC into forge assignments, dispatch all |
| `contract_broker.check` | Validate a feature's interface against its contract |

**Parallel execution groups:**
The Contract Broker groups assignments by dependency — goals with no inter-dependency are placed in the same parallel group and dispatched simultaneously. Each group runs only after its dependencies complete.

```json
{
  "parallel_groups": [
    ["goal-data-models", "goal-auth"],
    ["goal-order-api", "goal-listing-api"],
    ["goal-order-ui", "goal-tracking-ui"]
  ]
}
```

**SGG writes:** `ForgeAssignment` nodes (linked to Goals)
**Events emitted:** `odin.events.forge.assignments_ready`

---

### Feature Forge Agent
**Location:** `agents/forge/feature_forge/feature_forge_agent/agent.py`

The code-writing workhorse. One instance per specialisation, multiple instances run in parallel. Each instance is assigned a Goal and writes production-quality code against the Architecture Contract.

**Specialisations:**

| Role | `forge_type` | Focus |
|---|---|---|
| **API Forge** | `api` | REST endpoints, business logic, Pydantic models, async DB access |
| **Frontend Forge** | `frontend` | React/Next.js components, state, accessibility |
| **Data Forge** | `data` | Database schemas, migrations, ORM models, query optimisation |
| **Infra Forge** | `infra` | Dockerfiles, K8s manifests, Helm charts, IaC |

**What each agent receives:**
- Goal text + ID
- Selected architecture blueprint
- Full tech stack (language, packages per component)
- Hard constraints (to embed in code behaviour)
- Interface contract (API schema from SIR — must be honoured exactly)
- Style guide (naming, formatting, error handling conventions)

**What each agent produces:**
- Production code files (full content, not pseudocode)
- Matching test files
- SIR registry entry (endpoints it exposes)
- Implementation notes

**LLM settings:**
- Temperature: 0.2 (deterministic code)
- Max tokens: 8192 (for full file generation)
- Response format: `json_object` with `files[]` + `test_files[]`

**SGG writes:** `Feature` nodes + `IMPLEMENTS` edge to Goal

---

### Documentation Scribe Agent
**Location:** `agents/forge/scribe/scribe_agent/agent.py`

Listens for `odin.events.forge.feature_complete` and immediately generates documentation for that feature. Documentation is always in sync with the code — no manual docs debt.

**Task types:**
| Task | Description |
|---|---|
| `scribe.document` | Generate README section, API docs, ADRs for a feature |
| `scribe.changelog` | Generate full changelog for all built features |

**Output per feature:**
- **README section** — what this feature does, how to use it
- **API docs** — OpenAPI YAML or Markdown endpoint docs
- **ADRs** — Architecture Decision Records for non-obvious choices

**ADR Format:**
```markdown
# ADR-001: Use pgBouncer for connection pooling

**Status:** Accepted
**Context:** PostgreSQL has a max_connections limit. Under load, direct connections would be exhausted.
**Decision:** Route all DB connections through pgBouncer in transaction mode.
**Consequences:** ~5% overhead per connection; eliminates connection exhaustion under 10× load.
```

**SGG writes:** `Documentation` nodes, `DOCUMENTS` edges to Feature/Goal

---

## Gitea Integration

Completed code files are committed to Gitea — the living codebase. Each forge session creates a branch:
```
forge/{sgg_commit_id}
```

Each feature creates a commit:
```
feat(order-api): implement goal/{goal_id} — place order in 3 taps
```

This creates a full semantic audit trail: every commit is traceable to the Goal that produced it.

> **Note:** Gitea integration is wired in Phase 5 (Living Deployment). In Phase 3, files are returned in `AgentResult.data` and stored in the SGG as Feature nodes.

---

## Running Phase 3

```python
# Trigger the Contract Broker after Phase 2 completes
from odin_runtime.types import AgentTask
from odin_bus.client import NatsBus

async def trigger_forge():
    bus = NatsBus()
    await bus.connect()
    task = AgentTask(type="contract_broker.plan", payload={})
    await bus.publish("odin.tasks.contract_broker.contract_broker.plan", task.model_dump())
```

---

## Example: Forge on Food Delivery App

**Contract Broker output (4 goals → 4 assignments):**

| Goal | Component | Forge Type | Group |
|---|---|---|---|
| Browse restaurants | Restaurant Listing API | api | 2 |
| Place order | Order API | api | 2 |
| Track delivery | WebSocket Tracker | api | 3 |
| Offline support | Service Worker | infra | 3 |

**Parallel group 1** (data models — no dependencies):
→ Data Forge writes: `models.py` (SQLAlchemy), `migrations/0001_initial.sql`, `schemas.py` (Pydantic)

**Parallel group 2** (APIs — depend on data layer):
→ API Forge writes: `routers/restaurants.py`, `routers/orders.py`, tests

**Parallel group 3** (realtime + offline — depend on APIs):
→ API Forge writes: `websocket/tracker.py`
→ Infra Forge writes: `k8s/service-worker-configmap.yaml`

**Scribe writes after each:**
- `docs/features/browse-restaurants.md`
- `docs/features/place-order.md`
- `docs/adr/ADR-001-websocket-over-polling.md`

---

## Key Design Decisions

**Why parallel Forge Agents instead of one sequential agent?**
A sequential agent is a bottleneck. 4 parallel agents on a 4-goal project is 4× faster. On large projects (50+ goals), parallelism is not optional — it's the only practical approach.

**Why does the Contract Broker exist — why not let each Forge Agent read the AC itself?**
Without a broker, each agent would independently interpret the same architecture and create inconsistent interfaces. The Contract Broker is the single source of truth for who builds what, and prevents two agents from implementing the same endpoint differently.

**Why is temperature set to 0.2 for code generation?**
Code has deterministic correctness requirements. Higher temperature produces creative but often broken code. 0.2 gives enough variation to avoid degenerate local minima while keeping hallucination rate low.

**Why is documentation generated by a separate agent instead of inline?**
The Forge Agents are already at the max token limit generating code. Splitting documentation into a separate agent with its own context window produces significantly better docs — the Scribe sees the complete feature from the outside, just like a reader would.
