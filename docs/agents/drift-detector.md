# Drift Detector Agent

**Layer:** 6 — Oracle Loop
**Location:** `agents/oracle/drift/drift_agent/agent.py`
**Agent type:** `drift`

## Purpose
Continuously measures the gap between production behaviour and the original SGG intent. Detects all 6 types of intent drift. Triggers re-crystallisation when goals are no longer achievable or relevant.

## Task Types
| Task | Description |
|---|---|
| `drift.detect` | Full drift analysis against current SGG + telemetry |

## 6 Drift Types
| Type | Example |
|---|---|
| `performance` | P99 latency drifting from 45ms toward 200ms limit over weeks |
| `feature` | A feature is unreachable after a refactor |
| `data` | User cohort shifted: 60% enterprise vs 20% at launch |
| `usage` | Users repeatedly attempt unsupported workflows |
| `constraint` | Availability at 99.3% — approaching 99.5% hard limit |
| `goal` | Regulation changed: a goal is now legally prohibited |

## Drift Magnitude Scale
`0.0` = no drift → `1.0` = complete deviation from original intent  
Threshold > 0.7 = `odin.events.oracle.re_crystallise` triggered.

## SGG Writes
`DriftEvent` nodes per detected drift.

## Contract
```python
consumes: ["odin.tasks.drift.>", "odin.events.deployment.drift", "odin.events.deployment.breach"]
produces: ["odin.results.drift", "odin.events.oracle.drift_detected", "odin.events.oracle.re_crystallise"]
sgg_reads: ["Goal", "Constraint", "ConformanceCheck", "SentinelCheck"]
sgg_writes: ["DriftEvent"]
```
