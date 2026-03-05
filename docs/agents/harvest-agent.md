# Harvest Agent

**Layer:** 1 — Intent Crystallization
**Location:** `agents/intent/harvest/harvest_agent/agent.py`
**Agent type:** `harvest`

---

## Purpose
The entry point of the ODIN pipeline. Accepts raw human input in any form and extracts structured `Goal` nodes into the SGG. No other agent accepts unstructured human text.

## Task Types

| Task | Description |
|---|---|
| `harvest.extract_goals` | Extract goals from freeform text |
| `harvest.process_doc` | Extract goals from pre-extracted document text |

## Input / Output

**Input (`harvest.extract_goals`):**
```json
{"text": "I want to build a food delivery app where users order in under 3 taps."}
```

**Output (SGG writes):**
- `Goal` nodes (status: `"draft"`)
- `Constraint` nodes (implied constraints only)

**Events emitted:**
- `odin.events.sgg.updated` → triggers Ambiguity Resolver

## LLM Behaviour
- **Model:** `gemini/gemini-2.0-flash` (configurable)
- **Temperature:** 0.2
- **Response format:** `json_object` (Pydantic-validated)
- Each goal gets a `priority` (0–1), `confidence` (0–1), `persona` hint, and `implied_constraints` list

## Contract
```python
consumes: ["odin.tasks.harvest.>"]
produces: ["odin.results.harvest", "odin.events.sgg.updated"]
sgg_reads: []
sgg_writes: ["Goal", "Constraint"]
```
