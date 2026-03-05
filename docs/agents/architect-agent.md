# Architect Agent

**Layer:** 2 — Strategic Mind
**Location:** `agents/strategic/architect/architect_agent/agent.py`
**Agent type:** `architect`

---

## Purpose
Generates 3 competing architecture blueprints from the validated SGG. Each blueprint is optimised for a different primary concern. The Simulation Agent then selects the winner — not a human.

## Task Types

| Task | Description |
|---|---|
| `architect.design` | Generate 3 blueprints from SGG goals + constraints + personas |

## Blueprint Variants

| Blueprint | Optimised For | Typical Approach |
|---|---|---|
| A | Speed to market | Monolith or minimal microservices |
| B | Scale & performance | Cloud-native horizontal microservices |
| C | Cost efficiency | Serverless / managed services |

## Blueprint Contents
Each blueprint includes: component list (name, type, technology, scale strategy), data flows (from→to, protocol), deployment model, estimated monthly cost, and explicit trade-offs (pros/cons).

## SGG Writes
- `Architecture` nodes (status: `"candidate"`, one per blueprint)

## Events Emitted
- `odin.events.strategic.blueprints_ready`

## Contract
```python
consumes: ["odin.tasks.architect.>", "odin.events.intent.complete"]
produces: ["odin.results.architect", "odin.events.strategic.blueprints_ready"]
sgg_reads: ["Goal", "Constraint", "Persona"]
sgg_writes: ["Architecture"]
```
