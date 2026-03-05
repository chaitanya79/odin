# ODIN Architecture Overview

> **"Intent is the source of truth. Code is a derivative artifact."**

---

## System Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                     HUMAN INTENT SURFACE                        │
│                (Chat · Voice · Document Upload)                  │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  LAYER 1 │  INTENT CRYSTALLIZATION                               │
│  Harvest → Ambiguity Resolver → Persona Modeler → Constraint     │
│  Output: Semantic Goal Graph (SGG) committed                     │
└──────────────────────────┬──────────────────────────────────────┘
                           │ odin.events.intent.complete
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  LAYER 2 │  STRATEGIC MIND                                       │
│  Architect → Simulation → Tech Oracle → Dependency Sentinel      │
│  Output: Architecture Contract (AC) committed                    │
└──────────────────────────┬──────────────────────────────────────┘
                           │ odin.events.strategic.complete
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  LAYER 3 │  THE FORGE  ⚙️                                       │
│  N × Feature Forge Agents (parallel swarm)                       │
│  Contract Broker · Style Guardian · Documentation Scribe         │
│  Output: Living Codebase in Gitea                                │
└──────────────────────────┬──────────────────────────────────────┘
                           │ odin.events.forge.complete
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  LAYER 4 │  THE CRUCIBLE  🔥                                    │
│  Red Team · Fuzzing · Security · Compliance · ICC                │
│  Output: Validated Build                                         │
└──────────────────────────┬──────────────────────────────────────┘
                           │ odin.events.crucible.passed
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  LAYER 5 │  LIVING DEPLOYMENT  🌐                                │
│  Infrastructure · Canary · Sentinel · Healer · Chaos · Cost      │
│  Output: Production system                                       │
└──────────────────────────┬──────────────────────────────────────┘
                           │ Telemetry stream
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  LAYER 6 │  THE ORACLE LOOP  🔮                                  │
│  Drift Detector · Insight · Evolution Planner · Retrospective    │
│  Output: SGG mutations → feeds back to Layer 1                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Core Data Stores

| Store | Technology | What lives here |
|---|---|---|
| **Semantic Goal Graph** | Neo4j | Goals, Constraints, Personas, Architectures, TechStacks, Audits, Commits |
| **Message Bus** | NATS JetStream | All inter-agent tasks, results, events |
| **Semantic Interface Registry** | etcd + Avro | Agent I/O contracts, API schemas |
| **Living Codebase** | Gitea | Generated code (derivative artifact) |
| **Observability** | OpenTelemetry → Grafana | Traces, metrics, logs from all agents |

---

## Agent Identity Model

Every agent has a **SPIFFE SVID** (x.509 identity certificate):
```
spiffe://odin.local/agent/{agent_type}-{instance}
```

All agent-to-agent gRPC calls are **mTLS** using these SVIDs. An agent cannot impersonate another. The Guardian Agent (Phase 5) monitors for anomalous scope violations.

---

## Event-Driven Pipeline

The pipeline is **entirely event-driven** — no agent polls, no cron jobs.

```
Agent completes task
    │
    ├── Publishes result to odin.results.{agent_type}
    └── Emits domain event to odin.events.{layer}.{event}
              │
              └── Next agent(s) subscribe and auto-trigger
```

This means the pipeline is **infinitely parallelisable** — the Forge spawns N agents simultaneously, all listening on their own topics.

---

## Semantic Version Control

ODIN uses **intent-level versioning**, not byte-level diffs.

| Concept | Traditional Git | ODIN SVC |
|---|---|---|
| Commit | Changed bytes in files | Changed nodes in the SGG |
| Author | Developer who wrote code | Human who authored the intent |
| Branch | Alternative code path | Alternative goal interpretation |
| Merge | Diff reconciliation | Conflict resolution via Ambiguity Resolver |
| Tag | Code snapshot | SGG snapshot at deployment time |
| Blame | Who wrote this line | Who authored this goal |

---

## Technology Stack

| Domain | Choice | Rationale |
|---|---|---|
| Agent language | Python 3.12 | Best LLM ecosystem (LiteLLM, LangChain, etc.) |
| LLM router | LiteLLM | Provider-agnostic; swap Gemini/GPT/Claude via config |
| Message bus | NATS JetStream | Low-latency, durable, simple ops vs Kafka |
| Graph DB | Neo4j 5.18 | Native graph traversal for goal relationships |
| Contract registry | etcd + Avro | Distributed, strongly consistent schema store |
| Web framework | FastAPI | Async-first, OpenAPI auto-docs, Pydantic native |
| Frontend | Next.js 15 | React server components, WebSocket support |
| IaC | OpenTofu | Open-source Terraform fork for generated infra |
| Observability | OpenTelemetry | Vendor-agnostic traces, metrics, logs |
| CI runtime | Kubernetes Jobs | Isolated containers per Forge/Crucible agent |
