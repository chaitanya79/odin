# Intent Conformance Checker (ICC)

**Layer:** 4 — The Crucible
**Location:** `agents/crucible/icc/icc_agent/agent.py`
**Agent type:** `icc`

---

## Purpose
ODIN's most novel agent. Validates that the built software **genuinely satisfies the original human intent** — not just that tests pass. Operates at the semantic level, not the code level.

> Traditional testing: "Does the code compile and pass unit tests?"
> ICC: "Does this software truly deliver what the human intended?"

## Task Types

| Task | Description |
|---|---|
| `icc.check` | Full intent conformance check across all goals |
| `icc.diff` | Compare two SGG versions, detect intent drift |

## What ICC Catches (That Unit Tests Cannot)

| Example Drift | Unit Test Result | ICC Result |
|---|---|---|
| Checkout has 5 steps, goal said 3 taps | ✅ Pass (tests checkout function) | ❌ FAIL (UX doesn't match intent) |
| Error messages in technical jargon | ✅ Pass (error raised correctly) | ❌ FAIL (persona can't understand it) |
| Feature exists but buried 4 menus deep | ✅ Pass (feature works) | ❌ FAIL (persona can't discover it) |
| Real-time tracker updates every 30s | ✅ Pass (updates occur) | ❌ FAIL (not "real-time" per goal intent) |

## Conformance Score Per Goal
`0.0` = completely fails to satisfy intent
`1.0` = perfectly and obviously satisfies intent

## LLM Model
Uses **Gemini 1.5 Pro** (not Flash) — this is the highest-stakes reasoning task in the pipeline.

## Crucible Gate Condition
```python
crucible_passed = (
    overall_conformance >= 0.80     # 80% of goals genuinely satisfy intent
    and not critical_drift_detected  # No fundamental intent violation
    and open_critical_security == 0  # No open critical/high security findings
    and compliance_blockers == 0     # No failed hard compliance constraints
)
```

## SGG Writes
- `ConformanceCheck` nodes (one per goal)
- `VALIDATES` edges (ConformanceCheck → Goal)
- `CrucibleReport` node — the definitive Layer 4 verdict
- `SGGCommit` on pass — marks Layer 4 complete

## Events Emitted

| Event | Condition |
|---|---|
| `odin.events.crucible.passed` | All gates pass → Layer 5 begins |
| `odin.events.crucible.failed` | Any gate fails → Forge re-runs |

## Contract
```python
consumes: ["odin.tasks.icc.>"]
produces: ["odin.results.icc", "odin.events.crucible.icc_done",
           "odin.events.crucible.passed", "odin.events.crucible.failed"]
sgg_reads: ["Goal", "Persona", "Feature", "Constraint",
            "SecurityFinding", "ComplianceCheck", "FuzzResult"]
sgg_writes: ["ConformanceCheck", "CrucibleReport"]
```
