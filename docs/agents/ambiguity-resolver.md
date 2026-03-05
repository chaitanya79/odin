# Ambiguity Resolver Agent

**Layer:** 1 — Intent Crystallization
**Location:** `agents/intent/ambiguity/ambiguity_agent/agent.py`
**Agent type:** `ambiguity`

---

## Purpose
Reads all draft Goals from the SGG and ensures they are unambiguous and non-conflicting before the Strategic Mind begins. Generates the minimum number of clarifying questions needed.

## Task Types

| Task | Description |
|---|---|
| `ambiguity.assess` | Score all draft goals, identify conflicts, generate questions |
| `ambiguity.resolve` | Apply human answers and re-validate affected goals |

## Clarity Scoring
- Each goal gets a `clarity_score` 0.0–1.0
- Score ≥ 0.75 → `status: "validated"`
- Score < 0.75 → `status: "needs_clarification"` + clarifying question generated
- Max 5 questions per assessment (prevents decision fatigue)

## Conflict Detection
Conflicting goals are connected with a `CONFLICTS_WITH` edge in the SGG. Conflict description is stored on the edge and surfaced to the human via the Intent Surface.

## Events Emitted

| Event | When |
|---|---|
| `odin.events.intent.validated` | All goals have clarity ≥ 0.75, no conflicts |
| `odin.events.intent.clarification_needed` | Questions need human answers |

## Contract
```python
consumes: ["odin.tasks.ambiguity.>", "odin.events.sgg.updated"]
produces: ["odin.results.ambiguity", "odin.events.intent.clarification_needed", "odin.events.intent.validated"]
sgg_reads: ["Goal"]
sgg_writes: ["Goal"]
```
