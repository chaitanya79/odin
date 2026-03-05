# Sentinel Agent

**Layer:** 5 — Living Deployment
**Location:** `agents/deployment/sentinel/sentinel_agent/agent.py`
**Agent type:** `sentinel`

## Purpose
The runtime guardian of intent alignment. Checks all hard Constraints in the SGG against live production metrics every 60 seconds. Detects drift before users notice, breaches before SLAs are violated.

## Task Types
| Task | Description |
|---|---|
| `sentinel.check` | Single health check pass |
| `sentinel.watch` | Continuous monitoring loop (long-running) |

## Status Classification
| Status | Meaning | Event Emitted |
|---|---|---|
| `healthy` | All constraints satisfied | None |
| `degraded` | Trending toward violation | `deployment.drift` |
| `breached` | Constraint violated | `deployment.breach` |
| `critical` | Users actively failing | `deployment.breach` + page |

## Per-Constraint Output
Each check reports: constraint expression, measured value, status, and trend (stable / improving / degrading).

## SGG Writes
`SentinelCheck` nodes per run.

## Contract
```python
consumes: ["odin.tasks.sentinel.>", "odin.events.deployment.live"]
produces: ["odin.results.sentinel", "odin.events.deployment.breach", "odin.events.deployment.drift"]
sgg_reads: ["Constraint", "Goal"]
sgg_writes: ["SentinelCheck"]
```
