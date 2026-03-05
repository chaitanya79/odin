# ODIN Documentation

> **Orchestrated Development Intelligence Network**
> The world's first fully agentic software development lifecycle.

---

## Quick Navigation

| Section | Description |
|---|---|
| [Getting Started](./getting-started.md) | Run ODIN locally in 5 minutes |
| [Architecture Overview](./architecture/overview.md) | Full system design, data stores, event model |
| [Semantic Goal Graph](./architecture/sgg.md) | Node types, edge types, Cypher queries |
| [Agent Runtime](./architecture/agent-runtime.md) | Base class interface, types, OTel |

---

## Build Phases

| Phase | Status | Docs |
|---|---|---|
| **Phase 0** — Foundation | ✅ Complete | [→ docs](./phases/phase-0-foundation.md) |
| **Phase 1** — Intent Crystallization | ✅ Complete | [→ docs](./phases/phase-1-intent-layer.md) |
| **Phase 2** — Strategic Mind | ✅ Complete | [→ docs](./phases/phase-2-strategic-mind.md) |
| **Phase 3** — The Forge | ✅ Complete | [→ docs](./phases/phase-3-forge.md) |
| **Phase 4** — The Crucible | ✅ Complete | [→ docs](./phases/phase-4-crucible.md) |
| **Phase 5** — Living Deployment | ✅ Complete | [→ docs](./phases/phase-5-living-deployment.md) |
| **Phase 6** — Oracle Loop | ✅ Complete | [→ docs](./phases/phase-6-oracle-loop.md) |
| **Phase 7** — Hardening & Launch | ✅ Complete | [→ docs](./phases/phase-7-hardening.md) |

---

## Agent Reference

| Agent | Layer | Docs |
|---|---|---|
| [Harvest Agent](./agents/harvest-agent.md) | 1 — Intent | Text → structured Goals → SGG |
| [Ambiguity Resolver](./agents/ambiguity-resolver.md) | 1 — Intent | Scores goals, detects conflicts, asks questions |
| [Persona Modeler](./agents/persona-modeler.md) | 1 — Intent | Synthesises user personas from goals |
| [Constraint Extractor](./agents/constraint-extractor.md) | 1 — Intent | Extracts NFRs, commits SGG |
| [Architect Agent](./agents/architect-agent.md) | 2 — Strategic | Generates 3 competing blueprints |
| [Simulation Agent](./agents/simulation-agent.md) | 2 — Strategic | Scores + selects winning blueprint |
| [Tech Oracle](./agents/tech-oracle.md) | 2 — Strategic | Assigns concrete tech to every component |
| [Dependency Sentinel](./agents/dependency-sentinel.md) | 2 — Strategic | Audits for CVEs, licenses, supply chain risks |
| [Contract Broker](./agents/contract-broker.md) | 3 — Forge | Decomposes AC into parallel Forge assignments |
| [Feature Forge (API)](./agents/feature-forge.md) | 3 — Forge | Builds REST endpoints + business logic |
| [Feature Forge (Frontend)](./agents/feature-forge.md) | 3 — Forge | Builds React/Next.js components |
| [Feature Forge (Data)](./agents/feature-forge.md) | 3 — Forge | Builds schemas, migrations, ORM models |
| [Feature Forge (Infra)](./agents/feature-forge.md) | 3 — Forge | Builds Dockerfiles, K8s manifests, IaC |
| [Documentation Scribe](./agents/scribe-agent.md) | 3 — Forge | Generates README, API docs, ADRs per feature |
| [Red Team Agent](./agents/red-team-agent.md) | 4 — Crucible | Adversarially attacks codebase across 7 categories |
| [Fuzzing Agent](./agents/fuzzing-agent.md) | 4 — Crucible | Generates fuzz cases + Hypothesis property tests |
| [Security Agent](./agents/security-agent.md) | 4 — Crucible | OWASP Top 10 + ODIN policy security review |
| [Compliance Agent](./agents/compliance-agent.md) | 4 — Crucible | GDPR / PCI-DSS / HIPAA / WCAG compliance check |
| [ICC — Intent Conformance Checker](./agents/icc-agent.md) | 4 — Crucible | Validates software genuinely satisfies human intent |
| [Infrastructure Agent](./agents/infra-agent.md) | 5 — Deployment | Generates K8s / Helm / Dockerfile / IaC from AC |
| [Canary Agent](./agents/canary-agent.md) | 5 — Deployment | 5%→25%→50%→100% with SLO-gated auto-rollback |
| [Sentinel Agent](./agents/sentinel-agent.md) | 5 — Deployment | 60s monitoring loop against all hard constraints |
| [Self-Healer Agent](./agents/healer-agent.md) | 5 — Deployment | 7-step autonomous incident remediation |
| [Chaos Engineer Agent](./agents/chaos-agent.md) | 5 — Deployment | Controlled failure experiments for resilience validation |
| [Cost Optimizer Agent](./agents/cost-agent.md) | 5 — Deployment | Safe cost savings without breaching hard constraints |
| [Drift Detector](./agents/drift-detector.md) | 6 — Oracle | Detects 6 types of intent drift from production |
| [Insight Agent](./agents/insight-agent.md) | 6 — Oracle | Synthesises telemetry into proposed SGG mutations |
| [Evolution Planner](./agents/evolution-planner.md) | 6 — Oracle | Plans and applies targeted SGG evolution cycles |
| [Retrospective Agent](./agents/retrospective-agent.md) | 6 — Oracle | End-of-cycle retrospective + meta-learnings |

---

## API Reference

| Surface | Docs |
|---|---|
| [Intent Surface](./api/intent-surface.md) | REST endpoints + WebSocket event catalog |

---

## Core Philosophy

> **Intent is the Source of Truth.** Code is a derivative artifact.

1. Humans author *intent* — not code, not tickets
2. Agents are first-class engineers — every role maps to a specialised agent
3. Adversarial by default — everything built is immediately attacked
4. Continuous alignment — production is perpetually checked against original intent
