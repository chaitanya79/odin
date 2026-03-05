# Persona Modeler Agent

**Layer:** 1 — Intent Crystallization
**Location:** `agents/intent/persona/persona_agent/agent.py`
**Agent type:** `persona`

---

## Purpose
Synthesises 1–4 rich user personas from validated Goals. Personas give all downstream agents (Architect, Intent Conformance Checker) a human-centred frame of reference for decision-making.

## Task Types

| Task | Description |
|---|---|
| `persona.model` | Synthesise personas from all validated goals |

## Persona Structure
```json
{
  "name": "The Hungry City Worker",
  "archetype": "Busy professional ordering lunch on mobile",
  "goals_served": ["goal-uuid-1", "goal-uuid-2"],
  "context": "Ordering lunch during a 5-minute work break",
  "motivations": ["convenience", "speed", "reliability"],
  "pain_points": ["too many steps", "slow checkout", "app crashes on poor Wi-Fi"],
  "success_looks_like": "Order placed and confirmed in under 30 seconds"
}
```

## SGG Writes
- `Persona` nodes
- `ASSOCIATED_WITH` edges from Persona → Goal
- Updates `Goal.persona` field with primary persona name

## Contract
```python
consumes: ["odin.tasks.persona.>", "odin.events.intent.validated"]
produces: ["odin.results.persona"]
sgg_reads: ["Goal"]
sgg_writes: ["Persona"]
```
