# Constraint Extractor Agent

**Layer:** 1 — Intent Crystallization
**Location:** `agents/intent/constraint/constraint_agent/agent.py`
**Agent type:** `constraint`

---

## Purpose
The final Layer 1 agent. Extracts all non-functional requirements (NFRs) — both explicit and implied — from validated goals. Commits the SGG and signals the Strategic Mind to begin.

## Task Types

| Task | Description |
|---|---|
| `constraint.extract` | Extract all NFRs and commit SGG |

## Constraint Types

| Type | Auto-inferred When |
|---|---|
| `latency` | Goal mentions "fast", "quick", "instant", "real-time" |
| `availability` | Goal describes a service users depend on |
| `security` | Goal involves authentication or sensitive data |
| `accessibility` | Any user-facing UI goal |
| `compliance` | Personal data → GDPR; payments → PCI-DSS; health data → HIPAA |
| `cost` | Budget mentioned explicitly |
| `scalability` | Load / concurrent users mentioned |
| `data_retention` | Logs, history, or audit mentioned |

## Final Action
Calls `graph.commit_sgg()` → emits `odin.events.intent.complete` → triggers Strategic Mind.

## Contract
```python
consumes: ["odin.tasks.constraint.>"]
produces: ["odin.results.constraint", "odin.events.intent.complete"]
sgg_reads: ["Goal", "Persona"]
sgg_writes: ["Constraint"]
```
