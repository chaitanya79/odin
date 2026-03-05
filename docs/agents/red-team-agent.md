# Red Team Agent

**Layer:** 4 — The Crucible
**Location:** `agents/crucible/red_team/red_team_agent/agent.py`
**Agent type:** `red_team`

---

## Purpose
Adversarially attacks the built codebase across 7 attack categories to find vulnerabilities before the software reaches production. Higher creativity temperature (0.5) encourages novel attack vectors.

## Task Types

| Task | Description |
|---|---|
| `red_team.attack` | Full adversarial analysis of all built files |

## Attack Categories

| Category | What's Tested |
|---|---|
| `injection` | SQL, command, LDAP, SSTI, XSS injection vectors |
| `auth_bypass` | JWT weakness, session fixation, password enumeration |
| `authz_escalation` | IDOR, missing permission checks, privilege escalation |
| `business_logic` | Negative prices, race conditions, state machine abuse |
| `dos` | Regex bombs, unbounded loops, large payload bomb |
| `api_abuse` | Rate limit bypass, parameter pollution, mass assignment |

## Output Per Finding
Each attack scenario includes: CVSS score, affected file + line number, exact payload, expected vs. actual behaviour, and specific remediation.

## SGG Writes
- `SecurityFinding` nodes (source: `"red_team"`)

## Contract
```python
consumes: ["odin.tasks.red_team.>", "odin.events.forge.complete"]
produces: ["odin.results.red_team", "odin.events.crucible.red_team_done"]
sgg_reads: ["Feature", "Goal", "Constraint"]
sgg_writes: ["SecurityFinding"]
```
