# Security Agent

**Layer:** 4 — The Crucible
**Location:** `agents/crucible/security/security_agent/agent.py`
**Agent type:** `security`

---

## Purpose
Structured security review against OWASP Top 10, CWE Top 25, and ODIN's 9 built-in security policies. Produces a Security Score (0–100) — any score below 70 or any `critical` finding blocks the Crucible.

## Task Types

| Task | Description |
|---|---|
| `security.review` | Full OWASP + policy security review |

## ODIN Security Policies (P1–P9)

| Policy | Requirement |
|---|---|
| P1 | PII encrypted at rest (AES-256) + in transit (TLS 1.3+) |
| P2 | No secrets in code/env — use secrets manager |
| P3 | All SQL parameterised — no string concatenation |
| P4 | All inputs validated before use |
| P5 | Auth tokens < 24h TTL and rotatable |
| P6 | External calls: timeout + retry with exponential backoff |
| P7 | File uploads: virus scan + size limit |
| P8 | Audit logs for auth events, immutable |
| P9 | Dependency versions pinned, no `*` or `latest` |

## OWASP Top 10 Categories Checked
A01 Broken Access Control, A02 Crypto Failures, A03 Injection, A04 Insecure Design, A05 Security Misconfiguration, A06 Vulnerable Components, A07 Auth Failures, A08 Integrity Failures, A09 Logging Failures, A10 SSRF.

## Per-Finding Output
Each finding includes OWASP category, CWE ID, severity, affected file + line, violated ODIN policy, remediation, and a corrected code snippet.

## Gate Condition
`Security Score ≥ 70` AND `critical_count == 0` → security check passes.

## SGG Writes
- `SecurityFinding` nodes (source: `"security_agent"`)

## Contract
```python
consumes: ["odin.tasks.security.>"]
produces: ["odin.results.security", "odin.events.crucible.security_done"]
sgg_reads: ["Feature", "Constraint"]
sgg_writes: ["SecurityFinding"]
```
