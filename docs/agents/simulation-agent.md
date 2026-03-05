# Simulation Agent

**Layer:** 2 — Strategic Mind
**Location:** `agents/strategic/simulation/simulation_agent/agent.py`
**Agent type:** `simulation`

---

## Purpose
Scores every candidate architecture blueprint against every Constraint in the SGG. Selects the blueprint that best satisfies all **hard** constraints, with cost as a tiebreaker.

## Task Types

| Task | Description |
|---|---|
| `simulation.score` | Score all candidate blueprints and select the winner |

## Scoring Logic
For each (Blueprint × Constraint) pair:
- Predicts the expected value (e.g. "~95ms" for a latency constraint of "<200ms")
- Determines if the constraint is satisfied
- Assigns a confidence score 0–1

`overall_score` = weighted average across all constraints (hard constraints weighted 3×).

**Selection rule:** Highest `overall_score` among blueprints that satisfy ALL hard constraints. If tie → lowest `estimated_monthly_cost_usd`.

## SGG Writes
- Updates `Architecture.status` → `"selected"` or `"rejected"`
- Sets `Architecture.simulation_score` and `selection_rationale`

## Events Emitted
- `odin.events.strategic.architecture_selected`

## Contract
```python
consumes: ["odin.tasks.simulation.>", "odin.events.strategic.blueprints_ready"]
produces: ["odin.results.simulation", "odin.events.strategic.architecture_selected"]
sgg_reads: ["Architecture", "Constraint"]
sgg_writes: ["Architecture"]
```
