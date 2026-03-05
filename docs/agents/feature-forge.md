# Feature Forge Agent

**Layer:** 3 — The Forge
**Location:** `agents/forge/feature_forge/feature_forge_agent/agent.py`
**Agent type:** `forge_api` | `forge_frontend` | `forge_data` | `forge_infra`

---

## Purpose
The code-writing workhorse. Assigned one Goal by the Contract Broker; writes production-quality code, tests, and a SIR registry entry for that Goal's component.

## Task Types

| Task | Description |
|---|---|
| `forge.build` | Build code for the assigned goal |

## Specialisations

| Role | `config["role"]` | Builds |
|---|---|---|
| **API Forge** | `api` | FastAPI routers, Pydantic schemas, service layer, async DB access |
| **Frontend Forge** | `frontend` | Next.js pages, React components, client hooks, Tailwind styles |
| **Data Forge** | `data` | SQLAlchemy models, Alembic migrations, query functions, indexes |
| **Infra Forge** | `infra` | Dockerfiles, K8s manifests, Helm charts, OpenTofu modules |

## Context Given to Each Agent
- Goal text
- Selected architecture blueprint + tech stack (with specific packages)
- Hard constraints (embedded into code behaviour)
- Interface contract from SIR (API schema to honour exactly)
- ODIN code style guide

## Output
```json
{
  "files": [
    {"path": "app/routers/orders.py", "content": "...", "language": "python"}
  ],
  "test_files": [
    {"path": "tests/test_orders.py", "content": "...", "language": "python"}
  ],
  "registry_entry": {
    "endpoints": [{"method": "POST", "path": "/orders", "summary": "Place an order"}]
  },
  "notes": "Uses optimistic locking for concurrent order updates"
}
```

## LLM Settings
- Temperature: 0.2 (deterministic code generation)
- Max tokens: 8192
- Response format: `json_object`

## SGG Writes
- `Feature` nodes + `IMPLEMENTS` edges to Goals

## Events Emitted
- `odin.events.forge.feature_complete`

## Contract
```python
consumes: ["odin.tasks.forge.{role}.>"]
produces: ["odin.results.forge", "odin.events.forge.feature_complete"]
sgg_reads: ["Goal", "Architecture", "TechStack", "Constraint"]
sgg_writes: ["Feature"]
```
