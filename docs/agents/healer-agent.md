# Self-Healer Agent

**Layer:** 5 — Living Deployment
**Location:** `agents/deployment/healer/healer_agent/agent.py`
**Agent type:** `healer`

## Purpose
Autonomously remediates production incidents triggered by the Sentinel. Executes a structured 7-step escalation ladder — paginates humans only after all automated actions are exhausted.

## Task Types
| Task | Description |
|---|---|
| `healer.heal` | Diagnose root cause and apply remediation |

## 7-Step Escalation Ladder
1. **Pod restart** — CrashLoopBackOff, OOMKilled
2. **Scale up** — CPU/memory saturation
3. **Cache flush** — stale data causing errors
4. **Circuit breaker** — isolate failing downstream
5. **Traffic shift** — route away from degraded AZ
6. **Rollback** — revert to last stable build
7. **Page human** — all automated healing exhausted

Each action includes the exact kubectl or API command to execute.

## Outcomes
- `resolved: true` → `deployment.healed` event
- `resolved: false` → `deployment.escalated` event

## SGG Writes
`HealingAction` nodes per action taken.

## Contract
```python
consumes: ["odin.tasks.healer.>", "odin.events.deployment.breach"]
produces: ["odin.results.healer", "odin.events.deployment.healed", "odin.events.deployment.escalated"]
sgg_reads: ["Constraint", "SentinelCheck", "CanaryDeployment"]
sgg_writes: ["HealingAction"]
```
