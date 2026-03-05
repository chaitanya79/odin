# Phase 4 — The Crucible

**Status:** ✅ Complete
**Timeline:** Weeks 21–26
**Depends on:** Phase 3 (`odin.events.forge.complete`)

---

## Objective

Validate the built codebase from every angle — adversarial, fuzzing, security, compliance, and intent — before anything reaches production. The Crucible is ODIN's adversarial validation layer. Nothing exits without passing all five gates simultaneously.

**Input:** Built codebase (Feature nodes + files from Layer 3)
**Output:** `CrucibleReport` node in SGG — pass/fail verdict with full evidence

---

## Agent Pipeline

```
odin.events.forge.complete
    │
    ├──────────────────────────────────────────┐
    ▼                                          ▼
[Red Team Agent]                     [Fuzzing Agent]
     │                                         │
     ▼                                         ▼
[Security Agent]                    [Compliance Agent]
     │                (all 4 parallel)          │
     └───────────────────┬────────────────────-─┘
                         │ (all complete)
                         ▼
                  [ICC — Intent Conformance Checker]
                         │
                ┌────────┴────────┐
                ▼                 ▼
    odin.events.crucible    odin.events.crucible
          .passed                  .failed
              │                       │
    Layer 5 begins          Human reviews + Forge re-runs
```

---

## Agents

### Red Team Agent
**Location:** `agents/crucible/red_team/red_team_agent/agent.py`
**Full docs:** [red-team-agent.md](../agents/red-team-agent.md)

Adversarially attacks the codebase across 7 categories:

| Category | Examples |
|---|---|
| `injection` | SQL injection, XSS, SSTI, command injection |
| `auth_bypass` | JWT algorithm confusion, session fixation, weak tokens |
| `authz_escalation` | IDOR, missing role checks, mass assignment |
| `business_logic` | Negative quantities, price manipulation, race conditions |
| `dos` | Unbounded loops, large payload bombing, ReDoS |
| `api_abuse` | Rate limit bypass, parameter pollution, response scraping |

Each finding has a CVSS score and specific remediation steps.

**SGG writes:** `SecurityFinding` nodes (source: `"red_team"`)

---

### Fuzzing Agent
**Location:** `agents/crucible/fuzzing/fuzzing_agent/agent.py`
**Full docs:** [fuzzing-agent.md](../agents/fuzzing-agent.md)

Generates two types of test artefacts:

**Fuzz cases:** Targeted malformed inputs
- Boundary values (MAX_INT, -1, 0, MAX_INT+1)
- Unicode bombs (`\u0000`, right-to-left override, 100,000-char strings)
- Type coercion (string where int expected, array where string expected)
- Deeply nested JSON structures
- Null/undefined/missing required fields

**Property tests:** Hypothesis-style invariants
```python
@given(st.integers(), st.text())
def test_order_total_always_positive(quantity, product_id):
    result = calculate_order_total(quantity, product_id)
    assert result.total >= 0
```

**SGG writes:** `FuzzResult` nodes

---

### Security Agent
**Location:** `agents/crucible/security/security_agent/agent.py`
**Full docs:** [security-agent.md](../agents/security-agent.md)

Structured review against OWASP Top 10 + CWE Top 25 + ODIN's 9 built-in policies:

| ODIN Policy | Requirement |
|---|---|
| P1 | All PII encrypted at rest (AES-256) and in transit (TLS 1.3+) |
| P2 | No secrets in code or env vars — use secrets manager |
| P3 | All SQL parameterised — no string concatenation |
| P4 | All inputs validated before use |
| P5 | Auth tokens < 24h TTL and rotatable |
| P6 | All external calls have timeout + retry with exponential backoff |
| P7 | All file uploads virus-scanned and size-limited |
| P8 | Audit logs for all auth events, immutable |
| P9 | Dependency versions pinned, no `*` or `latest` |

Produces a **Security Score** (0–100). Score < 70 or any `critical` finding = Crucible fails.

**SGG writes:** `SecurityFinding` nodes (source: `"security_agent"`)

---

### Compliance Agent
**Location:** `agents/crucible/compliance/compliance_agent/agent.py`
**Full docs:** [compliance-agent.md](../agents/compliance-agent.md)

Checks every compliance `Constraint` from the SGG (extracted in Layer 1) against the built code:

| Regulation | Key Articles Checked |
|---|---|
| **GDPR** | Art.7 (consent), Art.13 (transparency), Art.17 (erasure), Art.32 (security) |
| **PCI-DSS** | Req.3 (store CHD encrypted), Req.6 (secure dev), Req.10 (logging) |
| **HIPAA** | §164.312 (access controls), §164.514 (de-identification) |
| **SOC2** | CC6 (logical access), CC7 (system ops), CC8 (change mgmt) |
| **WCAG 2.1 AA** | 1.4.3 (contrast ratio), 2.1.1 (keyboard nav), 4.1.2 (name/role/value) |

Status per check: `pass | fail | partial | not_applicable`

Any `fail` on a **hard** compliance constraint = Crucible fails.

**SGG writes:** `ComplianceCheck` nodes

---

### Intent Conformance Checker (ICC)
**Location:** `agents/crucible/icc/icc_agent/agent.py`
**Full docs:** [icc-agent.md](../agents/icc-agent.md)

**The most novel agent in ODIN.**

Traditional testing: *"Does the code compile and pass unit tests?"*  
ICC: *"Does this software TRULY deliver what the human intended?"*

For each validated Goal + Persona pair, the ICC asks:

> *"Would The Busy Shopper actually be able to place an order in under 3 taps using this code?"*

It catches things unit tests can't:
- A feature exists but the persona would never find it in the UI
- The checkout has 5 steps despite the goal saying 3 taps
- Error messages use technical jargon the target persona can't understand
- A real-time feature technically updates, but on a 30s delay no user would accept

**ICC uses Gemini 1.5 Pro** (not Flash) — this is the most critical reasoning task in the pipeline.

**Conformance score per goal:** 0.0–1.0  
**Crucible gate:** conformance ≥ 0.80 AND no critical drift AND no open critical security findings

**SGG writes:** `ConformanceCheck` nodes + `CrucibleReport` + `VALIDATES` edges + `SGGCommit`

---

## Crucible Gate Logic

The CrucibleReport contains the definitive verdict:

```python
crucible_passed = (
    overall_conformance >= 0.80     # ≥80% of goals genuinely satisfy intent
    and not critical_drift_detected  # No fundamental intent violations
    and open_critical_security == 0  # No unresolved critical/high security findings
    and compliance_blockers == 0     # No failed hard compliance constraints
)
```

| Outcome | Event | Next Step |
|---|---|---|
| ✅ Passed | `odin.events.crucible.passed` | Living Deployment (Phase 5) begins |
| ❌ Failed | `odin.events.crucible.failed` | Human reviews report → Forge re-runs affected goals |

**When Crucible fails**, the specific failed goals, security findings, and compliance gaps are returned so the Forge re-runs only the affected features — not the entire build.

---

## CrucibleReport Node Schema

```
CrucibleReport
  ├── overall_conformance: 0.0-1.0
  ├── passed_count: int
  ├── failed_count: int
  ├── critical_drift: bool
  ├── drift_summary: str
  ├── open_security_critical: int
  ├── compliance_blockers: int
  └── crucible_passed: bool
```

---

## Example: Food Delivery App Crucible Run

**Red Team finds:**
- RT-001 (HIGH): Order API missing rate limiting — replay attack allows duplicate orders
- RT-002 (MEDIUM): Product price queryable without auth (IDOR on `/api/products/{id}/price`)

**Fuzzing generates:**
- FZ-001: `quantity: -1` should be rejected but returns HTTP 200 with negative total
- FZ-002: `product_id: "\u0000"` causes SQL error (unparameterised path)

**Security Agent:**
- Score: 74/100
- FAIL: P3 (SQL injection path in search handler)
- FAIL: P5 (JWT has no expiry claim)

**Compliance Agent:**
- GDPR Art.17 (erasure): ✅ DELETE /api/users/{id} exists
- PCI-DSS: ❌ Card data stored unencrypted in order table
- WCAG 2.1 AA: ✅ All interactive elements have aria-labels

**ICC conformance checks:**
- "Place order in 3 taps" → 0.45 ❌ (checkout has 5 screens)
- "Track delivery real-time" → 0.92 ✅
- "Browse restaurants" → 0.88 ✅
- "Works offline" → 0.71 ❌ (partial — menu cached but checkout fails offline)

**Overall conformance: 0.74 → CRUCIBLE FAILED**

Forge re-runs: checkout flow, SQL injection fix, JWT fix, PCI-DSS card encryption.
Crucible re-runs. Iterates until passed.

---

## Key Design Decisions

**Why run Red Team + Fuzzing + Security + Compliance in parallel before ICC?**
The ICC needs to know about open security findings and compliance blockers to make a complete conformance judgement. Running the four in parallel (they're independent) and feeding their outputs to the ICC produces a single, unified verdict.

**Why does the ICC use Gemini Pro instead of Flash?**
Intent conformance requires multi-step reasoning over the full context (goals + personas + code). Flash is fast enough for structured extraction tasks (harvest, constraint). Pro is reserved for tasks where quality of reasoning directly determines whether the software ships.

**Why is the conformance threshold 80% (not 100%)?**
100% would make the pipeline impossibly strict — some goals have subjective interpretations. 80% means at least 4 in 5 goals must fully conform. Goals that only partially conform still require explicit acknowledgement before shipping.

**What happens after Crucible fails repeatedly?**
After 3 failed Crucible runs on the same goal, the Oracle Loop (Phase 6) is invoked preemptively — the goal itself may be ambiguous or technically infeasible as stated, requiring re-crystallisation.
