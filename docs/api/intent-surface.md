# Intent Surface API Reference

**Base URL:** `http://localhost:8000`
**Server:** `surfaces/intent-ui/main.py` (FastAPI + Uvicorn)

---

## REST Endpoints

### POST `/api/intent`
Submit free-form intent text. Triggers the Harvest → Ambiguity chain.

**Request:**
```json
{
  "text": "I want to build a food delivery app...",
  "session_id": "optional-uuid"
}
```

**Response:**
```json
{
  "session_id": "uuid",
  "status": "processing",
  "message": "Intent received. Harvest + Ambiguity agents are running."
}
```

---

### POST `/api/intent/answer`
Submit human answers to clarifying questions from the Ambiguity Resolver.

**Request:**
```json
{
  "session_id": "uuid",
  "answers": [
    {
      "goal_id": "goal-uuid",
      "question": "Does 'poor connectivity' mean offline mode or low-bandwidth?",
      "answer": "Full offline mode with cached data."
    }
  ]
}
```

**Response:**
```json
{
  "status": "processing",
  "message": "Answers submitted. Re-validating goals."
}
```

---

### POST `/api/intent/finalize`
Manually trigger the Persona Modeler + Constraint Extractor agents.

> Usually called automatically after all goals are validated.

**Response:**
```json
{
  "status": "processing",
  "message": "Modeling personas and extracting constraints."
}
```

---

### GET `/api/sgg`
Return the current state of the Semantic Goal Graph.

**Response:**
```json
{
  "goals": [
    {
      "id": "uuid",
      "text": "Customer can place an order in under 3 taps",
      "priority": 0.95,
      "confidence": 0.91,
      "status": "validated",
      "persona": "The Busy Shopper"
    }
  ],
  "constraints": [
    {
      "id": "uuid",
      "type": "latency",
      "expression": "P99 checkout < 3 seconds",
      "hard": true,
      "source": "implied"
    }
  ],
  "personas": [
    {
      "id": "uuid",
      "name": "The Busy Shopper",
      "description": "Mobile-first user who values speed"
    }
  ],
  "summary": {
    "goal_count": 4,
    "constraint_count": 7,
    "persona_count": 2,
    "validated_goals": 4
  }
}
```

---

### GET `/api/health`
Health check for monitoring.

**Response:**
```json
{
  "status": "ok",
  "layer": 1,
  "phase": "Intent Crystallization"
}
```

---

## WebSocket `/ws/pipeline`

Real-time agent event stream. Connect once; receive all agent results and system events.

**Connect:**
```javascript
const ws = new WebSocket('ws://localhost:8000/ws/pipeline');
ws.onmessage = (e) => {
  const event = JSON.parse(e.data);
  console.log(event);
};
```

**Event shapes:**

| Source Topic | Key Fields | Trigger |
|---|---|---|
| `odin.results.harvest` | `success`, `data.goal_count`, `data.ambiguities` | After goal extraction |
| `odin.results.ambiguity` | `data.ready_to_proceed`, `data.questions` | After ambiguity assessment |
| `odin.results.persona` | `data.persona_count`, `data.personas` | After persona modeling |
| `odin.results.constraint` | `data.constraint_count`, `data.layer1_complete` | After constraint extraction |
| `odin.events.intent.clarification_needed` | `questions: [{goal_id, question}]` | When goals need clarification |
| `odin.events.intent.validated` | `goal_count` | When all goals pass |
| `odin.events.intent.complete` | `goal_count`, `constraint_count`, `sgg_commit_id` | Layer 1 done |
| `odin.events.strategic.blueprints_ready` | `blueprint_count` | Architect done |
| `odin.events.strategic.architecture_selected` | `blueprint_id`, `rationale` | Simulation done |
| `odin.events.strategic.stack_selected` | `language`, `infra` | Tech Oracle done |
| `odin.events.strategic.complete` | `overall_risk`, `ready_for_forge` | Layer 2 done |
| `odin.events.strategic.blocked` | `blocker_count`, `risks` | CVE/license blocker |

---

## Running the Server

```bash
# Development (auto-reload)
uvicorn surfaces.intent-ui.main:app --reload --port 8000

# Production
uvicorn surfaces.intent-ui.main:app --host 0.0.0.0 --port 8000 --workers 1
```

> Use `--workers 1` — the agent bus connections are not forked safely across multiple processes. Use a reverse proxy (nginx) for horizontal scale.
