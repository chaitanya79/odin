# Phase 7 — Hardening & Launch

**Status:** ✅ Complete
**Timeline:** Weeks 41–48

---

## Objective

Harden the complete ODIN platform for production use, establish operational runbooks, finalize monitoring dashboards, and perform the full end-to-end validation of the pipeline from intent submission to a live, self-healing, self-improving production system.

---

## What Phase 7 Delivers

### 1. Production Readiness Checklist

All items must be verified before ODIN handles production workloads:

| Category | Checks |
|---|---|
| **Security** | All agent identities have SPIFFE SVIDs, mTLS between all services, secrets in Vault |
| **Observability** | OTel traces for every agent task, Grafana dashboards for all SGG layers |
| **Reliability** | All agents have restart policies, dead-letter queues for failed tasks |
| **Compliance** | GDPR data residency configured, audit logs enabled and immutable |
| **Cost** | Monthly budget alerts configured, Cost Optimizer baseline established |
| **Documentation** | All agents documented, runbooks complete, API reference published |

---

### 2. Operational Runbooks

| Runbook | Trigger | Steps |
|---|---|---|
| Crucible failure | ICC score < 0.80 | Review CrucibleReport → identify failed goals → trigger Forge re-run |
| Pipeline blocked by CVE | Sentinel finds critical CVE | Tech Oracle selects alternative → Dependency Sentinel re-runs |
| SGG corruption | Neo4j inconsistency | Restore from last SGGCommit → replay events from NATS after commit timestamp |
| Canary rollback storm | 3+ rollbacks in 24h | Pause canary → page on-call → review Crucible report for systematic issue |
| Drift score > 0.7 | Drift Detector | Review drift events → Evolution Planner → human approval for goal changes |
| Meta-learning backlog | > 10 unreviewed | Schedule ODIN operator review session |

---

### 3. Grafana Dashboard Structure

| Dashboard | Panels |
|---|---|
| **Pipeline Overview** | Layer progress, current status per agent, queue depths |
| **SGG Health** | Goal count by status, constraint satisfaction %, persona coverage |
| **Crucible Scorecard** | Conformance score over time, security score, compliance pass rate |
| **Deployment Status** | Canary stage, SLO compliance, error rate, P99 latency |
| **Sentinel Monitoring** | Constraint status grid, breach history, drift score |
| **Oracle Loop** | Drift events per cycle, insights adopted, evolution actions applied |
| **Cost** | Actual vs budget, savings found, per-service breakdown |

---

### 4. End-to-End Validation (E2E)

The E2E test submits a real intent through every layer and verifies:

```bash
# 1. Submit intent
curl -X POST http://localhost:8000/api/intent \
  -d '{"text": "Build a note-taking app with real-time sync and offline support."}'

# Expect within 60s:
# - Harvest: 3+ goals extracted and written to Neo4j
# - Ambiguity: All goals validated (or questions asked)
# - Persona: 2 personas synthesised
# - Constraint: NFRs extracted, SGG committed

# 2. Verify SGG
curl http://localhost:8000/api/sgg
# Expect: goals[], constraints[], personas[], summary.validated_goals == total

# 3. Check NATS for pipeline events
# Event stream should show: intent.complete → blueprints_ready → architecture_selected
#   → stack_selected → strategic.complete → ...

# 4. Check Neo4j for Architecture + TechStack nodes
# cypher: MATCH (a:Architecture {status:"selected"})-[:HAS_STACK]->(s) RETURN a, s

# 5. Verify Crucible passed
# cypher: MATCH (r:CrucibleReport {crucible_passed:true}) RETURN r LIMIT 1
```

---

### 5. Performance Benchmarks (Targets)

| Layer | Target Duration | Acceptable Max |
|---|---|---|
| Layer 1 complete | < 30 seconds | < 2 minutes |
| Layer 2 complete | < 60 seconds | < 5 minutes |
| Layer 3 (per goal) | < 90 seconds | < 10 minutes |
| Layer 4 (full Crucible) | < 5 minutes | < 15 minutes |
| Layer 5 (canary to 100%) | < 30 minutes | < 2 hours |
| Oracle Loop cycle | < 5 minutes | < 30 minutes |

---

### 6. Agent Configuration Reference

All agents read configuration from environment variables:

```bash
# Core
GOOGLE_API_KEY=                   # Gemini API key
LITELLM_DEFAULT_MODEL=gemini/gemini-2.0-flash

# Premium model for ICC only
ODIN_ICC_MODEL=gemini/gemini-1.5-pro

# Infrastructure
NATS_URL=nats://localhost:4222
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=odin_secret
ETCD_ENDPOINTS=http://localhost:2379

# Thresholds
ODIN_ICC_CONFORMANCE_THRESHOLD=0.80    # ICC minimum conformance
ODIN_SENTINEL_INTERVAL_SECONDS=60     # Sentinel check frequency
ODIN_CANARY_STAGES=5,25,50,100        # Traffic percentages
ODIN_MAX_CLARIFICATION_QUESTIONS=5    # Ambiguity Resolver limit
ODIN_CRUCIBLE_MAX_RETRIES=3           # Before Oracle pre-empt

# Observability
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_SERVICE_NAME=odin
```

---

### 7. ODIN Bootstrapping Itself

The ultimate validation of Phase 7: use ODIN to build the next version of ODIN.

Submit this intent to Layer 1:
> *"I want to build a platform that autonomously manages the entire software development lifecycle from human intent to production deployment, with continuous self-improvement."*

ODIN will extract this as its own goals, architect an improved version of itself, build the improvements, validate them in the Crucible, and deploy them through the Canary pipeline.

This is the moment ODIN becomes recursive — the first AI-first SDLC that develops itself.

---

## Phase 7 Sign-off Criteria

All of the following must be true before ODIN is considered production-ready:

- [ ] E2E test passes end-to-end on all 6 layers
- [ ] ICC conformance score ≥ 0.85 on the E2E test project
- [ ] Crucible passes with 0 critical security findings
- [ ] Canary reaches 100% without rollback on the E2E test project
- [ ] Sentinel runs for 24h without spurious alerts
- [ ] Self-Healer resolves at least 1 injected chaos experiment autonomously
- [ ] Oracle Loop completes 1 full cycle with a meaningful insight adopted
- [ ] All 48 agent docs complete and linked from docs/index.md
- [ ] All runbooks reviewed by at least 2 operators
- [ ] Cost Optimizer baseline report generated
