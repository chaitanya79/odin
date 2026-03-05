# Compliance Agent

**Layer:** 4 — The Crucible
**Location:** `agents/crucible/compliance/compliance_agent/agent.py`
**Agent type:** `compliance`

---

## Purpose
Checks all compliance `Constraint` nodes extracted in Layer 1 against the built code. Any failed **hard** compliance constraint blocks the Crucible.

## Task Types

| Task | Description |
|---|---|
| `compliance.check` | Check all compliance + accessibility SGG constraints |

## Regulations Checked

| Regulation | Key Articles |
|---|---|
| **GDPR** | Art.7 (consent), Art.13 (transparency), Art.17 (erasure), Art.32 (security) |
| **PCI-DSS** | Req.3 (CHD storage), Req.6 (secure dev lifecycle), Req.10 (audit logs) |
| **HIPAA** | §164.312 (technical safeguards), §164.514 (de-identification) |
| **SOC2** | CC6 (logical access), CC7 (ops), CC8 (change management) |
| **WCAG 2.1 AA** | 1.4.3 (contrast), 2.1.1 (keyboard nav), 4.1.2 (name/role/value) |

## Status Values
`pass` | `fail` | `partial` | `not_applicable`

## Per-Check Output
Each check includes: regulation, article, requirement, status, code evidence (path), gap if failing, and specific implementation remediation.

## Gate Condition
Zero `fail` statuses on **hard** constraints → compliance passes.

## SGG Writes
- `ComplianceCheck` nodes linked to `Constraint` nodes

## Contract
```python
consumes: ["odin.tasks.compliance.>"]
produces: ["odin.results.compliance", "odin.events.crucible.compliance_done"]
sgg_reads: ["Feature", "Constraint"]
sgg_writes: ["ComplianceCheck"]
```
