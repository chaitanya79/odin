# Phase 2 — Strategic Mind

**Status:** ✅ Complete
**Timeline:** Weeks 9–12
**Depends on:** Phase 1 (Intent Crystallization complete, `odin.events.intent.complete` emitted)

---

## Objective

Autonomously design, simulate, and validate the system architecture — no human architect needed. By the end of Phase 2, ODIN has selected the best architecture from three competing blueprints, assigned a concrete tech stack, and audited it for supply chain risks.

**Input:** Validated SGG (Goals + Constraints + Personas from Phase 1)
**Output:** Architecture Contract (AC) — selected blueprint + tech stack + dependency audit — committed to SGG

---

## Agent Pipeline

```
odin.events.intent.complete
    │
    ▼
[Architect Agent] ─────────► 3 competing blueprints written to SGG (status: "candidate")
    │
    ▼
[Simulation Agent] ─────────► Scores each blueprint vs constraints → marks winner (status: "selected")
    │
    ▼
[Tech Oracle Agent] ─────────► Assigns concrete technology to every component → TechStack node
    │
    ▼
[Dependency Sentinel] ───────► Audits for CVEs, licenses, supply chain risks
    │
    ├── approved  ──► SGG commit + odin.events.strategic.complete → Forge can begin
    └── blocked   ──► odin.events.strategic.blocked → Human reviews + re-runs
```

---

## Agents

### Architect Agent
**Location:** `agents/strategic/architect/architect_agent/agent.py`

Generates 3 blueprints from the validated SGG, each optimised for a different primary concern:

| Blueprint | Optimised For | Approach |
|---|---|---|
| **A** | Speed to market | Simplest viable architecture — monolith or minimal services |
| **B** | Scale & performance | Cloud-native, horizontally scalable microservices |
| **C** | Cost efficiency | Minimal infra spend — serverless where possible |

**Output per blueprint:**
```json
{
  "id": "B",
  "name": "Cloud-Native Microservices",
  "optimised_for": "scale",
  "components": [
    {"name": "Order API", "type": "api", "technology": "FastAPI", "scales_with": "horizontal"},
    {"name": "PostgreSQL", "type": "database", "technology": "PostgreSQL 16", "scales_with": "vertical"}
  ],
  "data_flows": [
    {"from": "Order API", "to": "PostgreSQL", "protocol": "async"}
  ],
  "deployment_model": "microservices",
  "estimated_monthly_cost_usd": 340,
  "tradeoffs": {
    "pros": ["Independently scalable services", "Zero downtime deploys"],
    "cons": ["Higher operational complexity", "Network latency between services"]
  }
}
```

**SGG writes:** `Architecture` nodes (status: `"candidate"`)
**Events emitted:** `odin.events.strategic.blueprints_ready`

---

### Simulation Agent
**Location:** `agents/strategic/simulation/simulation_agent/agent.py`

Scores every candidate blueprint against every `Constraint` node in the SGG.

**Scoring for each constraint:**
```json
{
  "constraint_expression": "P99 response time < 200ms",
  "predicted_value": "~95ms",
  "satisfies": true,
  "confidence": 0.82,
  "notes": "FastAPI + async DB driver achieves this at moderate load"
}
```

**Selection logic:**
- `overall_score` = weighted average of per-constraint scores
- Blueprint with highest score that satisfies all **hard** constraints wins
- If tie: prefer lower cost

**SGG writes:** Updates `Architecture.status` → `"selected"` or `"rejected"`, writes `simulation_score`
**Events emitted:** `odin.events.strategic.architecture_selected`

---

### Tech Oracle Agent
**Location:** `agents/strategic/tech_oracle/tech_oracle_agent/agent.py`

Makes **opinionated, specific** technology picks for every component. No vague suggestions.

**Selection criteria:**
1. Current ecosystem maturity (as of 2025–2026)
2. Constraint alignment (security, scale, compliance requirements)
3. OSS preference over proprietary where equivalent
4. Avoids EOL packages, packages with active CVEs, or abandoned projects

**Example output:**
```json
{
  "component_name": "Order API",
  "technology": "FastAPI 0.111",
  "package_name": "fastapi[standard]",
  "rationale": "Python-native, async-first, OpenAPI auto-generation, strong pydantic v2 integration",
  "alternatives_rejected": ["Django REST Framework (sync-first)", "Flask (no native async)"],
  "known_risks": []
}
```

**SGG writes:** `TechStack` node (stores full stack as JSON)
**Events emitted:** `odin.events.strategic.stack_selected`

---

### Dependency Sentinel Agent
**Location:** `agents/strategic/dependency/dependency_agent/agent.py`

The final gate before The Forge. Audits the stack for:

| Risk Type | Examples |
|---|---|
| `cve` | Known vulnerability in package version |
| `license` | GPL in commercial product; AGPL in SaaS |
| `deprecated` | Package unmaintained > 18 months |
| `supply_chain` | Single-maintainer, no security policy, no 2FA |
| `version_conflict` | Incompatible transitive dependency versions |

**Severity levels:** `critical` → `high` → `medium` → `low`

**Pipeline gate:**
- `approved: true` → commits `DependencyAudit` to SGG + emits `strategic.complete`
- `approved: false` (any `critical` or `high` risk) → emits `strategic.blocked`, halts Forge

**SGG writes:** `DependencyAudit` node + `SGGCommit` on approval

---

## Architecture Contract (AC)

At the end of Phase 2, the SGG contains a complete **Architecture Contract**:

```
Architecture (status: "selected")
  ├── blueprint_id + name + summary + deployment_model
  ├── component_count + estimated_monthly_cost_usd
  ├── simulation_score + selection_rationale
  └── TechStack
        ├── language_primary + infra_provider + container_runtime
        └── [per-component: technology, package, rationale]
           └── DependencyAudit
                 ├── overall_risk + approved + blocker_count
                 └── [per-risk: type, severity, description, remediation]
```

This is committed as an `SGGCommit` with message: `"Layer 2 complete: Architecture selected, stack audited"`

---

## Running Phase 2

Phase 2 runs automatically after Layer 1 completes (`odin.events.intent.complete`). To trigger manually:

```python
from odin_runtime.types import AgentTask
from odin_bus.client import NatsBus

async def trigger_architect():
    bus = NatsBus()
    await bus.connect()
    task = AgentTask(type="architect.design", payload={})
    await bus.publish("odin.tasks.architect.architect.design", task.model_dump())
```

Or via the Intent Surface (once Layer 1 is complete, a "Proceed to Architecture" button will appear).

---

## Example: Layer 2 on Food Delivery App

**Input (from Phase 1 SGG):**
- 4 goals: browse restaurants, place order, track delivery, offline support
- 7 constraints: latency, availability, GDPR, PCI-DSS, WCAG, scalability, cost
- 2 personas: Hungry City Worker, Restaurant Owner

**Architect Agent produces:**
- **Blueprint A** (speed): Django monolith + PostgreSQL + Celery — $90/month
- **Blueprint B** (scale): FastAPI microservices + Redis + PostgreSQL + Kafka — $340/month
- **Blueprint C** (cost): FastAPI + PlanetScale serverless DB + Vercel edge — $45/month

**Simulation Agent selects:** Blueprint B (scale)
> *"Blueprint C fails the 99.5% availability constraint — serverless cold starts. Blueprint A fails the scalability constraint. Blueprint B satisfies all hard constraints."*

**Tech Oracle assigns:**
- Order API → FastAPI 0.111
- Database → PostgreSQL 16 + pgBouncer
- Cache → Redis 7.2
- Queue → Apache Kafka 3.7
- Frontend → Next.js 15 + React 19

**Dependency Sentinel result:**
- 0 critical, 1 medium (Kafka `kafka-python` CVE — remediation: use `confluent-kafka-python` instead)
- `approved: true`

**Layer 2 committed** → The Forge (Phase 3) begins.

---

## Key Design Decisions

**Why generate 3 blueprints instead of 1?**
A single LLM-generated answer has high variance. Three competing blueprints with explicit simulation scoring produces a more reliable selection than asking the LLM to pick upfront. The Simulation Agent is grounded in the provable constraints.

**Why is the Dependency Sentinel the pipeline gate, not the Tech Oracle?**
Technology selection and supply chain auditing are separate concerns. The Tech Oracle optimises for fitness; the Sentinel ensures safety. Keeping them separate means the Oracle can be swapped (e.g., "prefer open-source only" variant) without changing the audit logic.

**What happens when the pipeline is blocked by a critical CVE?**
`odin.events.strategic.blocked` is emitted with the full risk list. The Operator Dashboard surfaces this to the human. The human can: accept the risk (override), request the Tech Oracle to select an alternative, or add the package to an allow-list. Unblocking re-triggers from the Dependency Sentinel.
