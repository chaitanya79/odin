# Semantic Goal Graph (SGG)

The SGG is **ODIN's source of truth**. It is a directed graph stored in Neo4j that captures the complete, structured representation of what the human wants to build.

> Code is regenerated from the SGG. The SGG is never regenerated from code.

---

## Node Types

### Goal
The fundamental unit of human intent.

| Property | Type | Description |
|---|---|---|
| `id` | UUID | Unique identifier |
| `text` | string | Human-readable goal statement |
| `priority` | float 0–1 | How critical this goal is (1.0 = core) |
| `confidence` | float 0–1 | Harvest Agent extraction confidence |
| `persona` | string | Primary user type this goal serves |
| `status` | enum | `draft` → `needs_clarification` → `validated` → `satisfied` → `violated` |
| `sgg_version` | int | Which semantic version this goal belongs to |
| `clarity_score` | float | Ambiguity Resolver's clarity assessment |

### Constraint
A measurable non-functional requirement.

| Property | Type | Description |
|---|---|---|
| `id` | UUID | Unique identifier |
| `type` | enum | `latency`, `throughput`, `availability`, `security`, `accessibility`, `compliance`, `cost`, `scalability`, `data_retention` |
| `expression` | string | Precise, measurable expression (e.g. `"P99 < 200ms"`) |
| `hard` | bool | `true` = must satisfy; `false` = should satisfy |
| `goal_id` | UUID | Source goal |
| `source` | enum | `explicit` (stated) or `implied` (inferred) |
| `rationale` | string | Why this constraint exists |

### Persona
A synthesised user archetype.

| Property | Type | Description |
|---|---|---|
| `id` | UUID | Unique identifier |
| `name` | string | Short persona name |
| `description` | string | One-line archetype |
| `use_cases` | list[str] | Primary motivations |
| `context` | string | Situation of use |
| `pain_points` | list[str] | Current frustrations |

### Architecture
A candidate system design blueprint.

| Property | Type | Description |
|---|---|---|
| `id` | UUID | Unique identifier |
| `blueprint_id` | "A"/"B"/"C" | Which blueprint variant |
| `name` | string | Blueprint name |
| `optimised_for` | enum | `speed`, `scale`, `cost` |
| `status` | enum | `candidate`, `selected`, `rejected` |
| `simulation_score` | float | Score from Simulation Agent |
| `estimated_monthly_cost_usd` | int | Cost projection |
| `deployment_model` | enum | `monolith`, `microservices`, `serverless`, `hybrid` |

### TechStack
The concrete technology assigned to the selected blueprint.

| Property | Type | Description |
|---|---|---|
| `language_primary` | string | e.g. `"Python"` |
| `infra_provider` | string | e.g. `"AWS"` |
| `container_runtime` | string | e.g. `"Docker + Kubernetes"` |
| `stack_json` | JSON | Full per-component stack array |

### DependencyAudit
Supply chain risk assessment of the TechStack.

| Property | Type | Description |
|---|---|---|
| `overall_risk` | enum | `clean`, `low`, `medium`, `high`, `critical` |
| `approved` | bool | Whether the Forge may proceed |
| `blocker_count` | int | Number of critical/high risks |
| `risks_json` | JSON | Full risk list |

### SGGCommit
A semantic version snapshot (equivalent of `git commit`).

| Property | Type | Description |
|---|---|---|
| `id` | UUID | Commit hash |
| `author` | string | Agent or human that triggered the commit |
| `message` | string | What changed |
| `timestamp` | ISO8601 | When committed |
| `goal_count` | int | Goals in this snapshot |

---

## Edge Types

| Edge | From | To | Meaning |
|---|---|---|---|
| `HAS_CONSTRAINT` | Goal | Constraint | Goal has this NFR |
| `CONFLICTS_WITH` | Goal | Goal | Goals cannot both be satisfied |
| `DEPENDS_ON` | Goal | Goal | Goal requires another |
| `ASSOCIATED_WITH` | Persona | Goal | Persona uses this feature |
| `SATISFIES` | Architecture | Goal | Blueprint satisfies this goal |
| `HAS_STACK` | Architecture | TechStack | Blueprint uses this stack |
| `HAS_AUDIT` | TechStack | DependencyAudit | Stack was audited |

---

## Example Queries (Cypher)

```cypher
-- All validated goals with their hard constraints
MATCH (g:Goal {status: "validated"})-[:HAS_CONSTRAINT]->(c:Constraint {hard: true})
RETURN g.text, c.expression ORDER BY g.priority DESC

-- The selected architecture and its stack
MATCH (a:Architecture {status: "selected"})-[:HAS_STACK]->(s:TechStack)
RETURN a.name, a.deployment_model, s.language_primary, s.infra_provider

-- Goals that conflict with each other
MATCH (g1:Goal)-[:CONFLICTS_WITH]->(g2:Goal)
RETURN g1.text, g2.text

-- All SGG commits (semantic history)
MATCH (c:SGGCommit) RETURN c.message, c.author, c.timestamp ORDER BY c.timestamp ASC
```

---

## Semantic Version Control API

```python
from odin_graph.client import SGGClient

graph = SGGClient("bolt://localhost:7687", "neo4j", "odin_secret")
await graph.connect()

# Commit the current SGG state
commit_id = await graph.commit_sgg(
    author="constraint_extractor",
    message="Layer 1 complete: 4 goals, 7 constraints"
)

# Read the full validated graph
goals = await graph.get_validated_sgg()
constraints = await graph.find_nodes("Constraint", {"hard": True})
```
