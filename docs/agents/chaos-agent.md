# Chaos Engineer Agent

**Layer:** 5 — Living Deployment
**Location:** `agents/deployment/chaos/chaos_agent/agent.py`
**Agent type:** `chaos`

## Purpose
Designs and evaluates controlled failure experiments aligned to the system's availability constraints. Validates resilience proactively — before users experience a real outage.

## Task Types
| Task | Description |
|---|---|
| `chaos.plan` | Design experiments for current architecture + constraints |
| `chaos.evaluate` | Evaluate experiment results against hypotheses |

## Experiment Types
| Type | Tool | Example Hypothesis |
|---|---|---|
| `pod_kill` | chaos-mesh | "System recovers within 10s when a pod is killed" |
| `network_partition` | chaos-mesh | "API remains operational when DB replica is isolated" |
| `latency_inject` | toxiproxy | "Checkout completes within 5s even with 200ms payment API latency" |
| `cpu_stress` | stress-ng | "HPA scales from 2→4 pods within 2 minutes under 80% CPU" |
| `db_failover` | manual | "Read replica promoted within 60s of primary failure" |

Every experiment has a **blast radius** (`isolated | service | cluster`) and an **abort condition** to stop immediately if something unexpected happens.

## SGG Writes
`ChaosExperiment` nodes (status: planned → passed | failed)

## Contract
```python
consumes: ["odin.tasks.chaos.>"]
produces: ["odin.results.chaos", "odin.events.deployment.chaos_done"]
sgg_reads: ["Architecture", "TechStack", "Constraint"]
sgg_writes: ["ChaosExperiment"]
```
