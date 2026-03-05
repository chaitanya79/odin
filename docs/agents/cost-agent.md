# Cost Optimizer Agent

**Layer:** 5 — Living Deployment
**Location:** `agents/deployment/cost/cost_agent/agent.py`
**Agent type:** `cost`

## Purpose
Checks actual infrastructure spend against the `cost` Constraint in the SGG. Recommends savings that are safe — only options with `risk: none | low` that cannot breach any hard performance or reliability constraint.

## Task Types
| Task | Description |
|---|---|
| `cost.analyse` | Analyse current resource spend and generate savings report |

## What It Checks
- Oversized instances (< 40% avg CPU/memory usage)
- Idle resources (running, 0 traffic)
- Expensive alternatives (NAT Gateway → NAT Instance)
- On-demand → Reserved for predictable baseline
- Cross-AZ data transfer cost
- Unused volumes / stale snapshots

## Safety Guarantee
Every optimisation is validated against hard constraints before recommendation. A latency-critical service will never be recommended to downsize if doing so would breach its P99 constraint.

## SGG Writes
`CostReport` nodes (current_usd, projected_usd, saving_usd, optimisations_json)

## Contract
```python
consumes: ["odin.tasks.cost.>"]
produces: ["odin.results.cost", "odin.events.deployment.cost_report"]
sgg_reads: ["Constraint", "TechStack", "InfraManifest"]
sgg_writes: ["CostReport"]
```
