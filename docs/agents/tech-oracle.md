# Tech Oracle Agent

**Layer:** 2 — Strategic Mind
**Location:** `agents/strategic/tech_oracle/tech_oracle_agent/agent.py`
**Agent type:** `tech_oracle`

---

## Purpose
Selects the optimal, specific technology for every component in the winning blueprint. Makes opinionated, data-driven picks — no vague "consider React or Vue" suggestions.

## Task Types

| Task | Description |
|---|---|
| `tech_oracle.select` | Assign concrete technology to every component in the selected blueprint |

## Selection Criteria (in order)
1. Constraint alignment (e.g. compliance requirements drive technology boundaries)
2. Ecosystem maturity as of 2025–2026
3. Open-source preference over proprietary where equivalent
4. Avoids: EOL packages, packages with active unfixed CVEs, abandoned projects (last commit > 18 months)

## Output Per Component
```json
{
  "component_name": "Order API",
  "technology": "FastAPI 0.111",
  "package_name": "fastapi[standard]",
  "rationale": "Async-first, OpenAPI auto-generation, pydantic v2 native",
  "alternatives_rejected": ["Django REST (sync-first)", "Flask (no native async)"],
  "known_risks": []
}
```

## SGG Writes
- `TechStack` node linked to the selected `Architecture`

## Events Emitted
- `odin.events.strategic.stack_selected`

## Contract
```python
consumes: ["odin.tasks.tech_oracle.>", "odin.events.strategic.architecture_selected"]
produces: ["odin.results.tech_oracle", "odin.events.strategic.stack_selected"]
sgg_reads: ["Architecture", "Constraint"]
sgg_writes: ["TechStack"]
```
