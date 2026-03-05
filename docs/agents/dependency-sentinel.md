# Dependency Sentinel Agent

**Layer:** 2 — Strategic Mind
**Location:** `agents/strategic/dependency/dependency_agent/agent.py`
**Agent type:** `dependency`

---

## Purpose
The final gate before The Forge. Audits the selected tech stack for supply chain risks. If any critical or high-severity risk is found, the pipeline is **blocked** until a human reviews.

## Task Types

| Task | Description |
|---|---|
| `dependency.audit` | Audit the selected TechStack node for risks |

## Risk Types Checked

| Risk Type | Example |
|---|---|
| `cve` | Known CVE in package version |
| `license` | GPL in commercial product; AGPL in SaaS |
| `deprecated` | Package not updated in > 18 months |
| `supply_chain` | Single maintainer, no security policy |
| `version_conflict` | Incompatible transitive dependency versions |

## Severity Levels
`critical` → `high` → `medium` → `low`

**Block condition:** Any `critical` or `high` risk → `approved: false`

## Pipeline Gate Behaviour

| Outcome | Event Emitted | Effect |
|---|---|---|
| `approved: true` | `odin.events.strategic.complete` | Layer 2 committed; Forge may begin |
| `approved: false` | `odin.events.strategic.blocked` | Pipeline halted; human review required |

## SGG Writes
- `DependencyAudit` node linked to TechStack
- `SGGCommit` (if approved) — marks Layer 2 complete

## Contract
```python
consumes: ["odin.tasks.dependency.>", "odin.events.strategic.stack_selected"]
produces: ["odin.results.dependency", "odin.events.strategic.complete", "odin.events.strategic.blocked"]
sgg_reads: ["TechStack"]
sgg_writes: ["DependencyAudit"]
```
