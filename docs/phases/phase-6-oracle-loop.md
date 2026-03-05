# Phase 6 — The Oracle Loop

**Status:** ✅ Complete
**Timeline:** Weeks 35–40
**Depends on:** Phase 5 (system running in production)

---

## Objective

Close the feedback loop between production reality and the original human intent. ODIN doesn't just maintain software — it evolves it. The Oracle Loop is the mechanism by which production data flows back into the Semantic Goal Graph, triggering targeted re-runs of any pipeline layer. ODIN becomes a self-improving system.

**Input:** Production telemetry (metrics, logs, traces) + SGG
**Output:** SGG mutations (new goals, updated constraints, refined personas) + Evolution cycles

---

## The Feedback Loop

```
┌─────────────────────────────────────────────────────────┐
│                   ORACLE LOOP                            │
│                                                          │
│  Production telemetry                                    │
│       │                                                  │
│       ▼                                                  │
│  [Drift Detector] ──────────────────────────────┐        │
│       │ drift events                            │        │
│       ▼                                         │        │
│  [Insight Agent] ────────────────────∣           │        │
│       │ proposed SGG mutations       │           │        │
│       ▼                              ▼           │        │
│  [Evolution Planner] ──────► SGG mutations applied        │
│       │ (triggers targeted pipeline re-runs)    │        │
│       │                                         │        │
│       ▼                                         │        │
│  [Retrospective Agent] ─────────────────────────┘        │
│       │ meta-learnings → ODIN improves itself            │
│       ▼                                                  │
│  odin.events.oracle.cycle_complete → next cycle begins   │
└─────────────────────────────────────────────────────────┘
```

---

## Agents

### Drift Detector Agent
**Location:** `agents/oracle/drift/drift_agent/agent.py`
**Full docs:** [drift-detector.md](../agents/drift-detector.md)

Detects 6 types of drift between production and the SGG:

| Drift Type | Example |
|---|---|
| `performance` | Latency P99 gradually rising over weeks |
| `feature` | A feature is no longer reachable after a refactor |
| `data` | User data distribution shifted (e.g., mobile users now 80%) |
| `usage` | Users are using the API in ways the personas didn't predict |
| `constraint` | An availability constraint satisfied at launch is now at risk |
| `goal` | The world changed and a goal is no longer relevant |

**Drift magnitude:** 0.0 (no drift) → 1.0 (complete deviation)

**When drift magnitude > 0.7** on a critical goal: emits `odin.events.oracle.re_crystallise` → Layer 1 restarts for that goal only.

---

### Insight Agent
**Location:** `agents/oracle/insight/insight_agent/agent.py`
**Full docs:** [insight-agent.md](../agents/insight-agent.md)

Synthesises production telemetry into proposed SGG mutations:

| Insight Type | Example → Proposed Mutation |
|---|---|
| `usage` | "80% of users abandon at step 3 of checkout" → Modify goal: "checkout in 2 taps" |
| `persona` | "40% of users are enterprise buyers, not consumers" → Add new Persona |
| `opportunity` | "Users are searching for bulk ordering which doesn't exist" → Add new Goal |
| `error` | "15% of orders fail due to address validation" → Add constraint: address API SLA |
| `performance` | "P99 degraded 40% since last release" → Tighten latency constraint |

Each insight has a `business_impact` rating and a specific `proposed_sgg_mutation`.

---

### Evolution Planner Agent
**Location:** `agents/oracle/evolution/evolution_agent/agent.py`
**Full docs:** [evolution-planner.md](../agents/evolution-planner.md)

Translates insights into an **Evolution Plan** — an ordered list of SGG mutations and pipeline re-triggers:

| Action | Invasiveness | Human Approval? |
|---|---|---|
| `param_tune` | Config change only | ❌ Auto |
| `constraint_update` | NFR change | ❌ Auto |
| `goal_refinement` | Modify existing goal text | ✅ Required |
| `new_goal` | Add new goal → re-triggers Layer 1 | ✅ Required |
| `feature_rebuild` | Re-run Forge for one goal | ❌ Auto |
| `re_architect` | Re-run Architect + Simulation | ✅ Required |
| `deprecate` | Mark goal inactive | ✅ Required |

**Targeted re-triggers:** When a new goal is added, only Layer 1 (Harvest Agent) re-runs for that specific goal — not the entire pipeline. ODIN is surgical, not destructive.

---

### Retrospective Agent
**Location:** `agents/oracle/retrospective/retrospective_agent/agent.py`
**Full docs:** [retrospective-agent.md](../agents/retrospective-agent.md)

End-of-cycle retrospective generated automatically. Contains:

1. **Conformance delta** — goals satisfied vs last cycle
2. **Insights adopted** — how many production learnings were acted on
3. **Drift summary** — how much drift was detected and resolved
4. **Cost actuals** — actual vs estimated monthly spend
5. **Meta-learnings** — improvements to ODIN's own agents, prompts, and thresholds

**Meta-learning example:**
```json
{
  "category": "agent_prompt",
  "learning": "Harvest Agent consistently misses implied availability constraints",
  "proposed_change": "Add explicit availability inference rule to HARVEST_SYSTEM_PROMPT"
}
```

Meta-learnings are reviewed by ODIN operators (humans who run ODIN itself) and applied to agent configs. This is how ODIN gets smarter across projects, not just within one.

---

## Oracle Loop Cycle

One complete Oracle Loop cycle:

```
1. Drift Detector runs                (triggered by: telemetry, timer, or breach event)
2. Insight Agent synthesises          (triggered by: drift_detected event)
3. Evolution Planner creates plan     (triggered by: insights_ready event)
4. Auto-apply actions applied         (param_tune, constraint_update, feature_rebuild)
5. Human-review actions surfaced      (new_goal, re_architect, deprecate)
6. Targeted pipeline re-runs          (only affected layers re-run)
7. Retrospective generated            (end of cycle)
8. SGGCommit recorded                  (cycle complete)
9. Next cycle begins automatically
```

Cycle cadence: continuous (triggered by events) with a minimum full sweep every 24 hours.

---

## The Self-Improvement Engine

The Oracle Loop makes ODIN unique among AI systems:

| Traditional CI/CD | ODIN Oracle Loop |
|---|---|
| Deploys code that passes tests | Deploys software that satisfies intent |
| Humans decide what to build next | Production data proposes what to build next |
| Features are added in sprints | Features evolve continuously |
| Technical debt accumulates | Intent drift triggers targeted rebuilds |
| No learning between projects | Meta-learnings improve agents across all projects |

---

## Key Design Decisions

**Why are some Evolution Plan actions auto-applied and others require human approval?**
Low-stakes changes (tighten a latency threshold, re-run Forge for one feature) have bounded risk. High-stakes changes (new goals, architecture changes, deprecating features) affect the entire system's direction and require human intent alignment.

**Why does re-crystallisation re-run only the affected goals, not the whole pipeline?**
Full pipeline re-runs on large projects would take hours. Surgical re-runs — triggered by goal-specific drift — take minutes. The SGG's graph structure makes dependency tracking exact: "which layers depend on this goal?" is a single graph traversal.

**Why are meta-learnings a first-class output?**
ODIN building software is valuable. ODIN making itself better at building software is exponentially more valuable. Meta-learnings are the mechanism through which ODIN's ROI compounds over time and across projects.
