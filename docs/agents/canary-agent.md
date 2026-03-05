# Canary Agent

**Layer:** 5 — Living Deployment
**Location:** `agents/deployment/canary/canary_agent/agent.py`
**Agent type:** `canary`

## Purpose
Progressive traffic routing with SLO-gated promotion. Sends 5% of production traffic to the new build, waits 5 minutes, checks SLOs from SGG constraints, and either promotes or rolls back — automatically.

## Task Types
| Task | Description |
|---|---|
| `canary.deploy` | Start a canary at 5% traffic |
| `canary.observe` | Evaluate metrics and decide: promote / hold / rollback |
| `canary.promote` | Force-promote to next stage |
| `canary.rollback` | Immediate manual rollback |

## Traffic Stages
`5% → 25% → 50% → 100%` — each stage requires a 5-minute clean SLO window.

## SLO Derivation
Thresholds are read from `Constraint` nodes (type: `latency`, `availability`) in the SGG. No hardcoded values. If the SGG changes the SLO, the Canary Agent respects it automatically.

## Events
- `canary_promoted` — stage advance
- `canary_rolled_back` — SLO breach
- `live` — 100% reached

## SGG Writes
`CanaryDeployment` nodes (build_id, current_percentage, status, slo_p99_ms)

## Contract
```python
consumes: ["odin.tasks.canary.>", "odin.events.deployment.infra_ready"]
produces: ["odin.results.canary", "odin.events.deployment.canary_promoted",
           "odin.events.deployment.canary_rolled_back", "odin.events.deployment.live"]
```
