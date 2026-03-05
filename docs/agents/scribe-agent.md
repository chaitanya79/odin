# Documentation Scribe Agent

**Layer:** 3 — The Forge
**Location:** `agents/forge/scribe/scribe_agent/agent.py`
**Agent type:** `scribe`

---

## Purpose
Auto-generates documentation for every completed feature — README sections, API docs, and Architecture Decision Records. Runs immediately after each `odin.events.forge.feature_complete` event. Documentation is always current.

## Task Types

| Task | Description |
|---|---|
| `scribe.document` | Generate docs for a single completed feature |
| `scribe.changelog` | Generate full changelog for all built features |

## What's Generated Per Feature

| Output | Format | Contents |
|---|---|---|
| README section | Markdown | What this feature does, usage, dependencies |
| API docs | OpenAPI YAML or Markdown | Endpoints, request/response schemas, errors |
| ADRs | Markdown (MADR format) | Non-obvious architectural choices with rationale |

## ADR Format
```markdown
# ADR-001: Use WebSocket over polling for delivery tracking

**Status:** Accepted
**Context:** Real-time tracking requires updates every 2-3 seconds.
**Decision:** WebSocket connections over polling — eliminates 95% of unnecessary HTTP calls.
**Consequences:** Server must maintain stateful connections; use Nginx sticky sessions.
```

## SGG Writes
- `Documentation` nodes
- `DOCUMENTS` edges from Documentation → Feature/Goal

## Contract
```python
consumes: ["odin.tasks.scribe.>", "odin.events.forge.feature_complete"]
produces: ["odin.results.scribe"]
sgg_reads: ["Feature", "Goal"]
sgg_writes: ["Documentation"]
```
