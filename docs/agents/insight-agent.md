# Insight Agent

**Layer:** 6 — Oracle Loop
**Location:** `agents/oracle/insight/insight_agent/agent.py`
**Agent type:** `insight`

## Purpose
Synthesises production telemetry and drift events into proposed SGG mutations. The mechanism by which production data proposes changes to human intent. ODIN learns from real usage.

## Task Types
| Task | Description |
|---|---|
| `insight.synthesise` | Generate insights from telemetry + drift events |

## Insight Types → Proposed Mutations
| Type | Example | Proposed Mutation |
|---|---|---|
| `usage` | 80% abandon at checkout step 3 | Modify goal: "checkout in 2 taps" |
| `persona` | 40% of users are enterprise buyers | Add new Persona node |
| `opportunity` | Users search for bulk ordering | Add new Goal node |
| `error` | 15% of orders fail on address validation | Add Constraint: address API SLA |
| `performance` | P99 degraded 40% since last release | Tighten latency constraint |

## Business Impact
Each insight is rated `high | medium | low`. High-impact insights surface prominently in the Operator Dashboard.

## SGG Writes
`Insight` nodes (type, title, proposed_sgg_mutation, business_impact, status: "proposed")

## Contract
```python
consumes: ["odin.tasks.insight.>", "odin.events.oracle.drift_detected"]
produces: ["odin.results.insight", "odin.events.oracle.insights_ready"]
sgg_reads: ["Goal", "Persona", "DriftEvent"]
sgg_writes: ["Insight"]
```
