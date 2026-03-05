# Contract Broker Agent

**Layer:** 3 — The Forge
**Location:** `agents/forge/contract_broker/contract_broker_agent/agent.py`
**Agent type:** `contract_broker`

---

## Purpose
Reads the Architecture Contract and decomposes it into individual Feature Forge assignments. Prevents two Forge Agents from implementing the same interface differently by maintaining the Semantic Interface Registry (SIR).

## Task Types

| Task | Description |
|---|---|
| `contract_broker.plan` | Decompose AC into parallel forge assignments, dispatch all |
| `contract_broker.check` | Validate a completed feature's interface against its contract |

## Parallel Assignment Groups
Goals without interdependencies are grouped and dispatched simultaneously:
```
Group 1 (no deps): [data-models, auth]
Group 2 (depends on group 1): [order-api, listing-api]
Group 3 (depends on group 2): [frontend-ui, tracking-ws]
```

## SGG Writes
- `ForgeAssignment` nodes (linked to Goals)

## Events Emitted
- `odin.events.forge.assignments_ready`

## Contract
```python
consumes: ["odin.tasks.contract_broker.>", "odin.events.strategic.complete"]
produces: ["odin.results.contract_broker", "odin.events.forge.assignments_ready"]
sgg_reads: ["Goal", "Architecture", "TechStack", "Constraint"]
sgg_writes: ["ForgeAssignment"]
```
