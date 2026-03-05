# Retrospective Agent

**Layer:** 6 — Oracle Loop
**Location:** `agents/oracle/retrospective/retrospective_agent/agent.py`
**Agent type:** `retrospective`

## Purpose
Auto-generates a comprehensive end-of-cycle retrospective. The mechanism by which ODIN learns — not just about the software it builds, but about how to build software better. Meta-learnings improve agents across all future projects.

## Task Types
| Task | Description |
|---|---|
| `retrospective.generate` | Generate end-of-cycle retrospective + commit SGG |

## Retrospective Contents
1. **Conformance delta** — goals satisfied vs last cycle (trend)
2. **Insights adopted** — how many production learnings were acted on
3. **Drift summary** — events detected, resolved, and outstanding
4. **Cost actuals** — actual vs estimated monthly spend
5. **Meta-learnings** — how ODIN itself should improve

## Meta-Learning Categories
| Category | Example |
|---|---|
| `agent_prompt` | "Harvest Agent misses implied availability constraints — add inference rule" |
| `pipeline_config` | "ICC P99 conformance checks take too long — add caching" |
| `threshold` | "ICC threshold of 0.80 too strict for UX-heavy goals — consider 0.75" |
| `strategy` | "Canary should use 5min SLO window for APIs, 15min for batch jobs" |

## Cycle Health
`excellent | good | needs_attention | critical`

## SGG Writes
`Retrospective` nodes + SGGCommit (marks cycle boundary in semantic version history).

## Contract
```python
consumes: ["odin.tasks.retrospective.>"]
produces: ["odin.results.retrospective", "odin.events.oracle.cycle_complete"]
sgg_reads: ["Goal", "ConformanceCheck", "DriftEvent", "Insight", "EvolutionPlan", "CostReport"]
sgg_writes: ["Retrospective"]
```
