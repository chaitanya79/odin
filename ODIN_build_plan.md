# ODIN Build Plan
### Building the World's First Fully Agentic Software Lifecycle

---

## Overview

ODIN is built as a **platform**, not a single app. It consists of a core runtime, a set of specialized agents, a shared knowledge graph, and a set of user-facing surfaces. The build follows a strict **dependency-first** order: infrastructure before agents, core agents before specialized agents, single-layer integration before full pipeline.

**Total timeline:** ~48 weeks (12 months)  
**MVP (Phase 0–2):** ~12 weeks — working Intent + Architecture layers  
**First complete pipeline:** ~32 weeks  

---

## Guiding Build Principles

1. **Ship a working layer before starting the next** — each phase produces usable output
2. **Agent-first** — no UI until the agent logic is sound
3. **Contract-driven** — every agent defines its I/O contract in the Semantic Interface Registry before writing code
4. **Test the novel parts hardest** — the Intent Conformance Checker and Drift Detector are the biggest technical risks

---

## Tech Stack Decisions

| Component | Technology | Rationale |
|---|---|---|
| **Monorepo** | Turborepo + pnpm | Fast builds, code sharing across agent packages |
| **Agent Runtime** | Python (core) + gRPC | LLM ecosystem, strong gRPC support |
| **LLM Layer** | LiteLLM (multi-provider) | Provider-agnostic; swap GPT/Gemini/Claude |
| **SGG Database** | Neo4j | Native graph DB; ideal for goal dependency graphs |
| **Message Bus** | NATS JetStream | Low-latency async messaging between agents |
| **Agent Auth** | SPIFFE/SPIRE (x.509 SVIDs) | Industry-standard zero-trust agent identity |
| **Contract Registry** | Apache Avro + etcd | Schema-enforced, distributed, strongly consistent |
| **Code Storage** | Gitea (self-hosted) | Code as artifact; SGG is the real source of truth |
| **Crucible Execution** | Kubernetes Jobs | Isolated fuzzing/red-team containers |
| **IaC Generation** | OpenTofu (Terraform fork) | Agent generates `.tf` files; fully open-source |
| **Observability** | OpenTelemetry → Grafana | Standard, agent-emitted traces and metrics |
| **Intent Surface UI** | Next.js 15 + WebSockets | Real-time streaming of agent activity to users |
| **Internal Agent API** | FastAPI + Pydantic | Fast, typed, schema-first agent endpoints |

---

## Monorepo Structure

```
odin/
├── core/
│   ├── runtime/         # ODIN Agent Runtime (OAR) — base agent class, lifecycle
│   ├── bus/             # NATS JetStream wrapper + topic registry
│   ├── registry/        # Semantic Interface Registry service
│   ├── graph/           # SGG Neo4j client + versioning engine
│   └── auth/            # SPIFFE/SPIRE identity + policy engine
│
├── agents/
│   ├── intent/          # Layer 1: Harvest, Ambiguity, Persona, Constraint
│   ├── strategic/       # Layer 2: Architect, Simulation, Tech Oracle, Dependency
│   ├── forge/           # Layer 3: Feature Forge, Contract Broker, Scribe
│   ├── crucible/        # Layer 4: Red Team, Fuzzing, Security, Compliance, ICC
│   ├── deployment/      # Layer 5: Infra, Canary, Sentinel, Healer, Chaos, Cost
│   └── oracle/          # Layer 6: Drift, Insight, Evolution, Retrospective
│
├── surfaces/
│   ├── dashboard/       # Next.js operator dashboard
│   ├── intent-ui/       # Intent Surface (chat + multimodal input)
│   └── api-gateway/     # External REST/GraphQL API for ODIN
│
├── infra/
│   ├── k8s/             # Kubernetes manifests
│   ├── terraform/       # Base cloud infra
│   └── monitoring/      # Grafana dashboards + alerting
│
└── docs/                # Architecture docs, agent contracts, runbooks
```

---

## Phase 0 — Foundation (Weeks 1–4)

**Goal:** A running agent runtime where any agent can be registered, identity-verified, and messaged.

### Deliverables
- **ODIN Agent Runtime (OAR)**: Base agent class with lifecycle hooks (`on_start`, `on_task`, `on_result`, `on_error`). Every agent in ODIN extends this.
- **NATS JetStream bus**: Typed topic registry; agents subscribe to task queues
- **SPIFFE/SPIRE**: Agent SVIDs issued at startup; all gRPC calls are mTLS
- **Neo4j SGG schema**: Node types: `Goal`, `Constraint`, `Persona`, `Conflict`. Edge types: `DEPENDS_ON`, `CONFLICTS_WITH`, `OWNED_BY`
- **Semantic Interface Registry (SIR)**: etcd-backed Avro schema store
- **Dev dashboard scaffold**: Basic Next.js shell showing registered agents + their status

### Key Technical Task
```python
# Every ODIN agent looks like this at its core
class OdinAgent(ABC):
    def __init__(self, identity: AgentIdentity, bus: NatsBus, registry: SIR):
        self.id = identity        # SPIFFE SVID
        self.bus = bus            # NATS JetStream
        self.registry = registry  # Semantic Interface Registry

    @abstractmethod
    async def on_task(self, task: AgentTask) -> AgentResult: ...

    async def declare_contract(self, contract: AgentContract): ...
    async def emit(self, topic: str, payload: dict): ...
    async def watch(self, topic: str, handler: Callable): ...
```

---

## Phase 1 — Intent Layer (Weeks 5–8)

**Goal:** A human can describe what they want to build in natural language (or upload a doc) and receive a validated Semantic Goal Graph.

### Agents to Build

#### 1.1 Harvest Agent
- **Input**: Freeform text, audio transcript, uploaded PDF/image
- **Output**: Structured `GoalDraft` objects → pushed to Neo4j
- **LLM Task**: Structured extraction with Pydantic schema validation
- **Key challenge**: Handling contradiction between stated goals

#### 1.2 Ambiguity Resolver Agent
- **Input**: Draft SGG from Harvest Agent
- **Output**: Clarification questions OR a confidence-scored final SGG
- **Logic**: Scores each `Goal` node for ambiguity; triggers Q&A loop if score < 0.75
- **Key challenge**: Knowing *when to stop* asking questions

#### 1.3 Persona Modeler Agent
- **Input**: Goal text + any uploaded research or analytics
- **Output**: `Persona` nodes attached to relevant `Goal` nodes in SGG
- **LLM Task**: Synthesize personas from goals + enriching with public UX research

#### 1.4 Constraint Extractor Agent
- **Input**: SGG + original text
- **Output**: `Constraint` nodes (latency SLAs, a11y, compliance, budget)
- **Logic**: Pattern matching + LLM extraction for implied constraints

### Deliverables
- Working Intent Surface UI (chat + doc upload)
- SGG viewable as interactive graph in dashboard
- **Semantic Version Control v1**: Snapshot SGG as a "commit" with timestamp + author

---

## Phase 2 — Strategic Mind (Weeks 9–12)

**Goal:** From a finalized SGG, autonomously produce an Architecture Contract representing the best system design.

### Agents to Build

#### 2.1 Architect Agent
- **Input**: Finalized SGG
- **Output**: 3 competing `ArchitectureBlueprint` candidates
- **Method**: Chain-of-thought prompting with domain templates (web app, data pipeline, mobile backend, etc.)
- **Stores**: Each blueprint in Neo4j as `Architecture` nodes linked to `Goal` nodes

#### 2.2 Simulation Agent
- **Input**: Architecture blueprints + `Constraint` nodes
- **Output**: Scored simulation report (cost/week, P99 latency estimate, scale ceiling)
- **Method**: Rules-based heuristics + LLM commentary; later: real simulators
- **Key output**: Recommended blueprint with justification

#### 2.3 Tech Oracle Agent
- **Input**: Recommended blueprint
- **Output**: Concrete tech stack per component
- **Data**: Live CVE feeds (OSV.dev), npm/PyPI popularity, benchmark databases
- **Key challenge**: Avoiding LLM training-data bias toward popular-but-stale choices

#### 2.4 Dependency Sentinel Agent
- **Input**: Tech stack from Tech Oracle
- **Output**: Risk report: license conflicts, CVE flags, deprecated packages
- **API**: OSV.dev, SPDX, Snyk API

### Deliverables
- Human-readable Architecture Contract (AC) rendered in dashboard
- **Human veto flow**: Dashboard lets operator reject a component with a note → re-runs Architect Agent with constraint

---

## Phase 3 — The Forge (Weeks 13–20)

**Goal:** Given an Architecture Contract, spawn a swarm of Feature Forge Agents that build the entire codebase in parallel.

> ⚠️ This is the most complex phase. Allocate the most time here.

### Agents to Build

#### 3.1 Feature Forge Agent (Base + Specializations)
- **Specializations**: `APIForgeAgent`, `FrontendForgeAgent`, `DataForgeAgent`, `InfraForgeAgent`
- **Input**: Feature spec from AC + relevant SGG nodes + interface contracts from SIR
- **Output**: Working code committed to Gitea, test file, inline docs
- **LLM method**: Multi-step: plan → outline → code → self-review → commit
- **Critical requirement**: Every generated function is tagged with its origin SGG `Goal` node ID

#### 3.2 Contract Broker
- **Role**: Runs as a sidecar service watching the SIR
- **Behavior**: When any agent declares a new interface or changes an existing one, Contract Broker:
  1. Validates it against the AC
  2. Notifies all consumer agents
  3. Triggers a re-generation task for affected consumers

#### 3.3 Semantic Interface Registry (Full Implementation)
- **Schema**: Avro-defined interface schemas stored in etcd
- **Versioning**: Semantic versioning of schemas with breaking-change detection
- **API**: gRPC service with `Declare`, `Lookup`, `Watch`, `Validate` endpoints

#### 3.4 Style Guardian Agent
- **Input**: Committed code
- **Output**: Style-corrected code OR rejection with explanation
- **Rules**: Language-specific linters + project style config from AC
- **Integrates with**: Gitea webhooks

#### 3.5 Documentation Scribe Agent
- **Input**: Function signatures + SGG context
- **Output**: Docstrings, README sections, API docs
- **Auto-commits**: Documentation alongside each code commit

### Key Innovation to Implement: Living Codebase Tagging
```python
# Every generated function is tagged at generation time
@odin_goal(sgg_node="goal_uuid_1234", confidence=0.92)
def place_order(user_id: str, cart_id: str) -> Order:
    """Generated by ForgeAgent-07 from Goal: 'User places order in <3 taps'"""
    ...
```
This tag enables the Intent Conformance Checker (Phase 4) to know *which goal each function serves*.

---

## Phase 4 — The Crucible (Weeks 21–26)

**Goal:** Attack every artifact produced by The Forge before it advances to deployment.

### Agents to Build

#### 4.1 Red Team Agent
- **Method**: Adversarial LLM with a "break this feature" objective
- **Techniques**: Role-playing as malicious user, injecting special characters, boundary conditions
- **Output**: `Vulnerability` reports linked to SGG goal nodes

#### 4.2 Fuzzing Agent
- **Tools**: `atheris` (Python), `go-fuzz` (Go), `libFuzzer` (C++)  
- **Infrastructure**: Isolated Kubernetes Jobs per fuzz target  
- **Coverage tracking**: Records hit/miss ratio; escalates uncovered paths

#### 4.3 Security Agent
- **SAST**: Semgrep with custom ODIN rules
- **DAST**: OWASP ZAP in headless mode against a sandbox deploy
- **Secret detection**: Gitleaks + Trufflehog
- **CVE**: OSV.dev scan on every dependency in the generated lockfile

#### 4.4 Compliance Agent
- **Profiles**: GDPR, HIPAA, SOC2 Type II, PCI-DSS, custom
- **Method**: Policy-as-code using OPA (Open Policy Agent)
- **Input**: Generated code + data flow map from AC
- **Output**: Compliance pass/fail with line-level citations

#### 4.5 Intent Conformance Checker (ICC) — The Crown Jewel
This is the most novel agent in ODIN. It answers: *"Does the running software actually satisfy the human's original intent?"*

**How it works:**
1. Reads each `Goal` node from the SGG
2. For each goal, synthesizes an end-to-end test scenario (using LLM + goal metadata)
3. Runs the scenario against the sandbox-deployed app using Playwright
4. Evaluates quantitative constraints (latency, tap count, accessibility score)
5. Reports: `INTENT_SATISFIED`, `INTENT_PARTIAL`, or `INTENT_VIOLATED`
6. All violations generate a feedback task routed back to The Forge

```
SGG Goal: "User places order in under 3 taps"
→ ICC synthesizes: [tap product] → [tap add to cart] → [tap checkout]
→ Playwright executes scenario, records tap count = 2, latency = 148ms
→ Constraint "latency < 200ms" ✅  Constraint "< 3 taps" ✅
→ INTENT_SATISFIED
```

---

## Phase 5 — Living Deployment (Weeks 27–32)

**Goal:** Autonomous Infrastructure provisioning, canary releases, and self-healing in production.

### Agents to Build

#### 5.1 Infrastructure Agent
- **Input**: Architecture Contract (AC) + target cloud (AWS/GCP/Azure)
- **Output**: Generated OpenTofu `.tf` files → applied automatically
- **Key capability**: Reads the AC's component graph and generates the right resources (ECS, GKE, RDS, etc.)

#### 5.2 Canary Agent
- **Traffic routing**: Istio VirtualService weights for progressive delivery
- **Decision logic**: Compares error rate, P99 latency, and business KPIs between canary and baseline
- **Rollback**: Automatic within seconds of threshold breach

#### 5.3 Sentinel Agent
- **Telemetry**: OpenTelemetry SDK injected into every generated service at forge time
- **Business KPIs**: Tracks goal-specific metrics (orders/min, error rate, conversion)
- **Sends**: Structured telemetry to Oracle Loop (Phase 6)

#### 5.4 Self-Healing Agent
- **Triggers**: On anomaly signal from Sentinel
- **Actions**: Rolling restart, horizontal scale-out, config patch, circuit breaker activation
- **Escalation**: If 3 autonomous fixes fail → pages human operator

#### 5.5 Chaos Engineer Agent
- **Tools**: Generates Chaos Mesh experiments
- **Schedule**: Runs chaos experiments daily in a rolling off-peak window
- **Reports**: Weaknesses discovered → feeds back to Crucible for hardening

#### 5.6 Cost Optimizer Agent
- **Data source**: Cloud billing APIs (AWS Cost Explorer, GCP Billing)
- **Actions**: Right-sizes instances, identifies idle resources, recommends reserved instances
- **Budget guardrail**: Never spends above the budget constraint from the SGG

---

## Phase 6 — Oracle Loop (Weeks 33–38)

**Goal:** Close the feedback loop — detect when production behavior drifts from original intent and autonomously evolve the system.

### Agents to Build

#### 6.1 Drift Detector
- **Compares**: Live Sentinel telemetry vs. SGG goal constraints in real time
- **Example**: SGG says "P99 < 200ms" — Sentinel reports P99 = 340ms over 2 hours → **DRIFT DETECTED**
- **Action**: Creates a `DriftEvent` node in Neo4j + routes to Evolution Planner

#### 6.2 Insight Agent
- **Input**: User behavior telemetry (sessions, flows, drop-offs)
- **Output**: Candidate new `Goal` nodes not in the original SGG
- **Example**: "78% of users tap the same product 3 times before purchasing → suggest 'persistent compare' feature"

#### 6.3 Evolution Planner
- **Input**: `DriftEvent` nodes + Insight Agent proposals
- **Output**: Prioritized list of SGG mutations (new goals, updated constraints)
- **Human touchpoint**: Surfaces proposals in dashboard for Intent Author review
- **Auto-applies**: Low-risk configuration changes (e.g., autoscaling targets)

#### 6.4 Retrospective Agent
- **Tracks**: Forge agent efficiency, Crucible pass rates, Canary rollback frequency
- **Updates**: Agent prompts and heuristics to improve future runs
- **The ODIN learning flywheel**: Each pipeline run makes the next one faster and more accurate

---

## Phase 7 — Hardening & Launch (Weeks 39–48)

### 7.1 End-to-End Integration Testing
- Build 3 real applications entirely through ODIN (dogfooding)
- Target apps: simple CRUD API, e-commerce checkout flow, data pipeline
- Measure: Time from intent to deployed app vs. traditional approach

### 7.2 Security Audit
- External penetration test of the agent trust model
- Red team the Guardian Agent (the agent that watches other agents)
- Audit the Dead Man's Switch failsafe

### 7.3 Performance Benchmarking
- Forge throughput: lines of code generated per minute
- ICC accuracy rate vs. human QA baseline
- Canary decision latency: time from anomaly to rollback decision

### 7.4 Onboarding
- Intent Surface public beta
- "ODIN Quickstart": build a TODO app in under 10 minutes with zero code
- Published architecture docs and agent API specs

---

## MVP Milestone (Week 12)

By week 12, ODIN can:
1. Accept a natural language description of an app
2. Produce a validated Semantic Goal Graph
3. Generate a recommended Architecture Contract
4. Show a human the proposed design for review/veto

**This alone replaces:** Product manager → BA → architect handoff (typically 4–8 weeks in traditional SDLC)

---

## Team Composition

| Role | Headcount | Focus |
|---|---|---|
| Agent Runtime Engineer | 2 | OAR, NATS, SPIFFE, gRPC |
| LLM / Prompt Engineer | 3 | All 24+ agent prompts and chain-of-thought pipelines |
| Backend Engineer | 3 | SGG/Neo4j, SIR/etcd, Gitea integration |
| Security Engineer | 1 | Zero-trust model, agent auth, Crucible tooling |
| DevOps / Platform | 2 | Kubernetes, OpenTofu, Grafana, NATS |
| Frontend Engineer | 2 | Intent Surface UI, Operator Dashboard |
| QA / Conformance | 1 | Intent Conformance Checker (ICC) design + validation |
| **Total** | **14** | |

---

## Key Technical Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| LLM output non-determinism breaks contracts | High | Strict Pydantic schema validation + retry with escalation |
| Forge agents enter infinite loops or circular deps | Medium | Contract Broker detects cycles + halts |
| Intent Conformance Checker false positives | High | Calibration dataset of known-good goal/app pairs |
| Runaway infra costs from Infrastructure Agent | Medium | Hard budget ceiling enforced at provisioning time |
| Agent identity compromise (prompt injection) | Medium | Input sanitization + Guardian Agent anomaly detection |
| Regulatory pushback on "no human code review" | High | Audit trail for every line of code: SGG→agent→commit |

---

## Success Metrics

| Metric | Target |
|---|---|
| Time from intent to deployed MVP | < 4 hours |
| Intent Conformance rate (ICC pass) | > 90% on first Forge run |
| Canary rollback accuracy | > 99.5% (catch bad deploys before 5% traffic) |
| Security Agent CVE detection rate | Match or beat Snyk baseline |
| Cost vs. traditional dev team | < 20% of equivalent engineer-months |
