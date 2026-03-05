# Phase 1 — Intent Crystallization

**Status:** ✅ Complete
**Timeline:** Weeks 5–8
**Depends on:** Phase 0 (Foundation)

---

## Objective

Transform raw human thought into a computable, unambiguous Semantic Goal Graph. After Phase 1, ODIN has a complete, validated, structured representation of what the human wants — ready for the Strategic Mind to architect against.

**Input:** Natural language (text, transcript, document)
**Output:** Validated SGG with Goals, Constraints, Personas — committed as a semantic version

---

## Agent Pipeline

```
Human Input
    │
    ▼
[Harvest Agent] ──────────► Writes Goal nodes (status: "draft")
    │
    ▼ (auto-triggered)
[Ambiguity Resolver] ──────► Validates goals, generates questions if needed
    │                         Writes goal.status = "validated" | "needs_clarification"
    │
    ▼ (after all validated)
[Persona Modeler] ─────────► Writes Persona nodes, links to goals
    │
    ▼
[Constraint Extractor] ────► Writes Constraint nodes, commits SGG
    │
    ▼
odin.events.intent.complete ──► Signals Strategic Mind (Phase 2)
```

---

## Agents

### Harvest Agent
**Location:** `agents/intent/harvest/harvest_agent/agent.py`
**Full docs:** [harvest-agent.md](../agents/harvest-agent.md)

The entry point of the ODIN pipeline. The only agent that accepts raw human input.

**Task types:**
| Task | Input | Output |
|---|---|---|
| `harvest.extract_goals` | `{"text": "..."}` | Goal nodes written to SGG |
| `harvest.process_doc` | `{"doc_text": "..."}` | Same as above (doc already extracted) |

**LLM usage:**
- Model: `gemini/gemini-2.0-flash` (configurable via `LITELLM_DEFAULT_MODEL`)
- Prompt: Structured extraction with Pydantic schema validation
- Response format: `json_object` enforced
- Temperature: 0.2 (low, for consistency)

**SGG writes:**
- `Goal` nodes (status: `"draft"`)
- `Constraint` nodes (implied constraints only)

**Events emitted:**
- `odin.events.sgg.updated` → triggers Ambiguity Resolver

---

### Ambiguity Resolver
**Location:** `agents/intent/ambiguity/ambiguity_agent/agent.py`
**Full docs:** [ambiguity-resolver.md](../agents/ambiguity-resolver.md)

Reads all draft Goals from the SGG and ensures none are ambiguous or contradictory before architecture begins.

**Task types:**
| Task | Input | Output |
|---|---|---|
| `ambiguity.assess` | `{}` | Scored goals, questions list, conflict edges |
| `ambiguity.resolve` | `{"answers": [...]}` | Updated goals after human answers |

**Clarity scoring:**
- Each goal gets a `clarity_score` 0.0–1.0
- Goals with score ≥ 0.75 → `status: "validated"`
- Goals with score < 0.75 → `status: "needs_clarification"` + question generated
- Maximum 5 clarifying questions per assessment

**Conflict detection:**
- Conflicting goals get a `CONFLICTS_WITH` edge in the SGG
- Conflict description is stored on the edge

**Events emitted:**
- `odin.events.intent.validated` (all ready) → triggers Persona + Constraint
- `odin.events.intent.clarification_needed` (questions needed) → surfaces to UI

---

### Persona Modeler
**Location:** `agents/intent/persona/persona_agent/agent.py`
**Full docs:** [persona-modeler.md](../agents/persona-modeler.md)

Synthesizes 1–4 user personas from validated goals. Personas give all downstream agents a human-centered frame of reference.

**Task types:**
| Task | Input | Output |
|---|---|---|
| `persona.model` | `{}` | Persona nodes linked to goals |

**Persona structure:**
```json
{
  "name": "The Busy Shopper",
  "archetype": "Mobile-first user who values speed above all",
  "goals_served": ["goal-uuid-1", "goal-uuid-2"],
  "context": "Ordering lunch during a 5-minute break",
  "motivations": ["convenience", "speed"],
  "pain_points": ["too many taps", "slow checkout"],
  "success_looks_like": "Order placed without looking up from phone"
}
```

**SGG writes:**
- `Persona` nodes
- `ASSOCIATED_WITH` edges from Persona → Goal
- Updates `Goal.persona` field with persona name

---

### Constraint Extractor
**Location:** `agents/intent/constraint/constraint_agent/agent.py`
**Full docs:** [constraint-extractor.md](../agents/constraint-extractor.md)

The final Layer 1 agent. Extracts all non-functional requirements, both explicit and implied.

**Task types:**
| Task | Input | Output |
|---|---|---|
| `constraint.extract` | `{}` | Constraint nodes + SGG commit |

**Constraint types extracted:**

| Type | Example Expression | Usually Hard? |
|---|---|---|
| `latency` | `P99 response time < 200ms` | Yes |
| `throughput` | `Supports 10,000 concurrent users` | Yes |
| `availability` | `99.9% uptime SLA` | Yes |
| `security` | `All PII encrypted at rest (AES-256)` | Yes |
| `accessibility` | `WCAG 2.1 AA compliant` | Yes |
| `compliance` | `GDPR Article 17 — right to erasure` | Yes |
| `cost` | `Infrastructure cost < $500/month` | No |
| `scalability` | `Horizontally scalable to 10× baseline` | No |
| `data_retention` | `Audit logs retained for 90 days` | Yes |

**Automatic inference rules:**
- Any goal mentioning "fast" / "quick" → add latency constraint
- Any goal involving payments → add PCI-DSS compliance
- Any goal involving personal data → add GDPR compliance
- Any user-facing goal → add WCAG 2.1 AA accessibility

**Final action:** Calls `graph.commit_sgg()` and emits `odin.events.intent.complete`

---

## Intent Surface (UI + API)
**Location:** `surfaces/intent-ui/`

### REST API

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/intent` | POST | Submit text intent → triggers Harvest + Ambiguity |
| `/api/intent/answer` | POST | Submit clarification answers → Ambiguity Resolver |
| `/api/intent/finalize` | POST | Trigger Persona + Constraint agents |
| `/api/sgg` | GET | Return current SGG (goals, constraints, personas) |
| `/api/health` | GET | Health check |
| `/ws/pipeline` | WebSocket | Stream live agent events to browser |

### WebSocket Events

Events streamed over `/ws/pipeline`:

| Event Source | When |
|---|---|
| `odin.results.harvest` | Harvest agent completes goal extraction |
| `odin.results.ambiguity` | Ambiguity assessment done |
| `odin.results.persona` | Persona modeling done |
| `odin.results.constraint` | Constraint extraction + SGG commit done |
| `odin.events.intent.clarification_needed` | Questions need human answers |
| `odin.events.intent.validated` | All goals validated |
| `odin.events.intent.complete` | Layer 1 pipeline complete |

### UI Features
- 💬 Chat interface for submitting intent (text + Ctrl+Enter)
- 📡 Live agent event stream via WebSocket
- 📊 Real-time SGG panel (Goals, Constraints, Personas)
- ⚠️ Inline clarification Q&A cards when ambiguity is detected
- 🎯 Pipeline progress indicator (Harvest → Ambiguity → Persona → Constraint)

---

## Running Phase 1

```bash
# 1. Start infrastructure (Phase 0 prerequisite)
docker compose up -d

# 2. Install dependencies
pip install uv && uv pip install -r surfaces/intent-ui/requirements.txt

# 3. Configure environment
cp .env.example .env
# Add: GOOGLE_API_KEY=your_key

# 4. Launch the Intent Surface
uvicorn surfaces.intent-ui.main:app --reload --port 8000

# 5. Open http://localhost:8000
```

---

## Example: Full Layer 1 Run

**Input to Intent Surface:**
```
I want to build a food delivery app where customers can browse local
restaurants, place an order, and track their delivery in real time.
Checkout should take less than 3 taps. The app needs to work in areas
with poor connectivity.
```

**Harvest Agent output (SGG Goals):**
```json
[
  {"text": "Customer can browse local restaurants", "priority": 0.8, "status": "draft"},
  {"text": "Customer can place an order in under 3 taps", "priority": 0.95, "status": "draft"},
  {"text": "Customer can track delivery in real time", "priority": 0.85, "status": "draft"},
  {"text": "App works in poor connectivity areas", "priority": 0.7, "status": "draft"}
]
```

**Ambiguity Resolver output:**
- Goals 1, 2, 3 → validated (clarity ≥ 0.75)
- Goal 4 → needs clarification: *"Does 'poor connectivity' mean offline mode (cached data) or low-bandwidth degraded mode?"*

**Human answers → goals re-validated.**

**Persona Modeler output:**
```json
{"name": "The Hungry City Worker", "archetype": "Busy professional ordering lunch on mobile"}
{"name": "The Restaurant Owner", "archetype": "SMB owner managing incoming orders"}
```

**Constraint Extractor output:**
```
latency:    "Checkout flow P99 < 3 seconds"          [hard, implied]
latency:    "Real-time tracking refresh < 5 seconds"  [hard, implied]
availability: "99.5% uptime"                          [hard, implied]
compliance: "GDPR Article 17 — right to erasure"      [hard, implied]
compliance: "PCI-DSS Level 1 for payment data"        [hard, implied]
accessibility: "WCAG 2.1 AA"                          [hard, implied]
scalability: "Offline cache for last-viewed restaurants" [soft, explicit]
```

**SGG committed** — Layer 1 complete. Strategic Mind can proceed.

---

## Key Design Decisions

**Why auto-trigger the Ambiguity Resolver from the Harvest Agent?**
The pipeline should feel conversational — not like filling out a form. Submitting intent should feel like pressing send on a message. The chain happens automatically, with the UI surfacing only what requires human input.

**Why a max of 5 clarifying questions?**
Decision fatigue. Five questions is the maximum before the human experience degrades. The Ambiguity Resolver is designed to find the *highest-leverage* questions first.

**Why does the Constraint Extractor auto-infer GDPR/PCI/WCAG?**
Most developers don't think about compliance until it's too late. By inferring these constraints from goal semantics (personal data → GDPR), ODIN makes compliance a first-class citizen from day one.

**Why emit `intent.complete` from the Constraint Extractor, not the Persona Modeler?**
Constraints are what the Strategic Mind needs to score architectures. Personas are context, not blockers. The Constraint Extractor is the natural gate.
