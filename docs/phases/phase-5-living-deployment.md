# Phase 5 — Living Deployment

**Status:** ✅ Complete
**Timeline:** Weeks 27–34
**Depends on:** Phase 4 (`odin.events.crucible.passed`)

---

## Objective

Deploy the Crucible-validated build to production using progressive delivery, continuously monitor it against SGG constraints, self-heal incidents autonomously, validate resilience under controlled chaos, and optimise cost — all without human intervention unless escalated.

**Input:** Crucible-passed build + Architecture Contract
**Output:** Running production system in continuous alignment with original intent

---

## Agent Pipeline

```
odin.events.crucible.passed
    │
    ▼
[Infrastructure Agent] ──────► Generates K8s / Helm / Dockerfile / IaC / CI-CD
    │
    ▼
[Canary Agent] ───────────────► 5% → 25% → 50% → 100% progressive rollout
    │                            Auto-rollback if SLO breached at any stage
    ▼
odin.events.deployment.live
    │
    ├──────────────────────────────────────┐
    ▼                                      ▼
[Sentinel Agent] (60s loop)       [Chaos Engineer Agent]
Monitors all hard constraints      Injects controlled failures
    │                                      │
    ▼                                      ▼
[Self-Healer Agent]               [Cost Optimizer Agent]
Auto-remediates incidents          Finds safe savings quarterly
```

---

## Agents

### Infrastructure Agent
**Location:** `agents/deployment/infra/infra_agent/agent.py`
**Full docs:** [infra-agent.md](../agents/infra-agent.md)

Generates a complete, immediately-deployable IaC package from the Architecture Contract.

**Output files:**
| Type | Examples |
|---|---|
| Kubernetes | `Deployment`, `Service`, `HPA`, `PodDisruptionBudget`, `NetworkPolicy` |
| Helm | `values.yaml`, `Chart.yaml`, per-component templates |
| OpenTofu | Provider config, resource modules, variables, outputs |
| Dockerfiles | Multi-stage builds, non-root user (1001), distroless/alpine base |
| CI/CD | GitHub Actions workflow with build → test → push → deploy stages |

**Non-negotiable constraints applied to all generated IaC:**
- All containers run as UID 1001 (non-root)
- Resource limits MUST be set on every container
- Secrets only from Kubernetes Secrets / External Secrets Operator
- All pods have liveness + readiness probes
- HPA on all stateless services (min: 2, max: 10)

---

### Canary Agent
**Location:** `agents/deployment/canary/canary_agent/agent.py`
**Full docs:** [canary-agent.md](../agents/canary-agent.md)

Progressive traffic routing with automatic SLO-gated promotion:

```
5% ──(5min SLO check OK)──► 25% ──(5min SLO check OK)──► 50% ──► 100%
         │                           │
    SLO BREACH                  SLO BREACH
         ▼                           ▼
    AUTO-ROLLBACK              AUTO-ROLLBACK
```

SLO thresholds are derived directly from `Constraint` nodes of type `latency` and `availability` in the SGG. No hardcoded values.

**Events:**
- `odin.events.deployment.canary_promoted` — after each stage advance
- `odin.events.deployment.canary_rolled_back` — on SLO breach
- `odin.events.deployment.live` — when 100% reached

---

### Sentinel Agent
**Location:** `agents/deployment/sentinel/sentinel_agent/agent.py`
**Full docs:** [sentinel-agent.md](../agents/sentinel-agent.md)

The runtime guardian. Runs every 60 seconds. Compares production metrics against every hard `Constraint` in the SGG and classifies findings:

| Status | Meaning | Response |
|---|---|---|
| `healthy` | All constraints satisfied | No action |
| `degraded` | Constraint trending toward violation | `drift` event → Oracle Loop |
| `breached` | Constraint clearly violated | `breach` event → Self-Healer |
| `critical` | System failing users | `breach` event + page |

---

### Self-Healer Agent
**Location:** `agents/deployment/healer/healer_agent/agent.py`
**Full docs:** [healer-agent.md](../agents/healer-agent.md)

7-step escalation ladder, executed in order, stopping when resolved:

1. Pod restart (OOMKilled / CrashLoopBackOff)
2. Scale up (CPU/memory saturation)
3. Cache flush (stale data errors)
4. Circuit breaker open (downstream failing)
5. Traffic shift (AZ degradation)
6. Rollback (recent deploy is root cause)
7. Page human (all automated remediation exhausted)

Generates the exact `kubectl` or API command for each action.

---

### Chaos Engineer Agent
**Location:** `agents/deployment/chaos/chaos_agent/agent.py`
**Full docs:** [chaos-agent.md](../agents/chaos-agent.md)

Proactively validates resilience before each production promotion using controlled experiments:

| Experiment Type | Tool | Validates |
|---|---|---|
| Pod termination | chaos-mesh | Kubernetes self-healing |
| Network partition | chaos-mesh | Service mesh resilience |
| Latency injection | toxiproxy | Downstream timeout handling |
| CPU stress | stress-ng | Autoscaling trigger |
| Database failover | Manual | Replica promotion speed |

Every experiment has a **hypothesis** (what should happen) and **abort condition** (when to stop immediately).

---

### Cost Optimizer Agent
**Location:** `agents/deployment/cost/cost_agent/agent.py`
**Full docs:** [cost-agent.md](../agents/cost-agent.md)

Runs quarterly. Checks actual spend against the `cost` constraint in the SGG. Recommends only **safe** savings (risk: `none` or `low`) that cannot breach any hard performance or reliability constraint.

Common optimisations found:
- Oversized instances (< 40% average utilisation)
- Idle resources (0 traffic)
- NAT Gateway → NAT Instance for low-traffic environments
- On-demand → Reserved for predictable baseline load
- Cross-AZ data transfer reduction

---

## Phase 5 SGG Additions

New node types written by Phase 5 agents:

| Node | Written By | Key Fields |
|---|---|---|
| `InfraManifest` | Infra Agent | file_count, deployment_order, env_vars |
| `CanaryDeployment` | Canary Agent | build_id, current_percentage, status, slo_p99_ms |
| `SentinelCheck` | Sentinel Agent | status, violation_count, recommended_action |
| `HealingAction` | Self-Healer | action_type, target, command, resolved |
| `ChaosExperiment` | Chaos Agent | type, hypothesis, blast_radius, status |
| `CostReport` | Cost Agent | current_usd, projected_usd, saving_usd |

---

## Key Design Decisions

**Why Canary over blue-green?**
Blue-green requires double the infrastructure at promotion time. Canary is more surgical — it exposes a small % of real production traffic to the new build, giving real user signal rather than synthetic test signal.

**Why does the Sentinel derive SLO thresholds from the SGG instead of hardcoding them?**
If hardcoded, thresholds become stale. The Constraint node is the source of truth — if a business decides to tighten from 200ms to 100ms, they update the SGG. The Sentinel picks it up automatically on the next cycle.

**Why does the Self-Healer stop at 7 steps before paging humans?**
Step 7 (page human) has real business cost — interrupts a person's sleep. Steps 1–6 cover 95%+ of production incidents from empirical on-call data. Paging is a last resort, not a reflex.
