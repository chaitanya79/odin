# Evolution Planner Agent

**Layer:** 6 — Oracle Loop
**Location:** `agents/oracle/evolution/evolution_agent/agent.py`
**Agent type:** `evolution`

## Purpose
Translates insights and drift events into an ordered Evolution Plan. Decides what changes are safe to auto-apply, what requires human approval, and which pipeline layers to re-trigger. The engine of continuous, autonomous improvement.

## Task Types
| Task | Description |
|---|---|
| `evolution.plan` | Create evolution plan from insights + drift events |
| `evolution.apply` | Apply approved mutations to the SGG |

## Evolution Actions (Ordered by Invasiveness)
| Action | Auto-Apply? | Triggers |
|---|---|---|
| `param_tune` | ✅ Yes | Config change only |
| `constraint_update` | ✅ Yes | NFR tightened / relaxed |
| `goal_refinement` | ❌ Human review | Goal text updated |
| `new_goal` | ❌ Human review | Layer 1 re-triggered for new goal |
| `feature_rebuild` | ✅ Yes | Layer 3 re-triggered for one goal |
| `re_architect` | ❌ Human review | Layers 2–5 re-triggered |
| `deprecate` | ❌ Human review | Goal marked inactive |

## Surgical Re-Triggers
When a goal changes, only the layers that depend on that goal re-run — not the full pipeline. The SGG graph tracks dependencies exactly.

## SGG Writes
`EvolutionPlan` nodes + SGGCommit on application.

## Contract
```python
consumes: ["odin.tasks.evolution.>", "odin.events.oracle.insights_ready"]
produces: ["odin.results.evolution", "odin.events.oracle.evolution_plan_ready",
           "odin.events.intent.harvest"]   # Can re-trigger Layer 1
sgg_reads: ["Goal", "Insight", "DriftEvent", "ConformanceCheck"]
sgg_writes: ["EvolutionPlan"]
```
