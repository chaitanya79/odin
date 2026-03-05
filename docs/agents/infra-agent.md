# Infrastructure Agent

**Layer:** 5 — Living Deployment
**Location:** `agents/deployment/infra/infra_agent/agent.py`
**Agent type:** `infra`

## Purpose
Generates production-ready IaC from the Architecture Contract the moment the Crucible passes. Output is immediately deployable — no manual YAML editing.

## Task Types
| Task | Description |
|---|---|
| `infra.generate` | Generate full IaC package for selected architecture |

## Generated Artefacts
- **Kubernetes:** Deployment, Service, HPA (min 2/max 10), PodDisruptionBudget, NetworkPolicy
- **Helm:** Chart.yaml + values.yaml per component
- **OpenTofu:** Resource modules, variables, outputs
- **Dockerfiles:** Multi-stage, non-root UID 1001, distroless/alpine base
- **CI/CD:** GitHub Actions: build → test → push → deploy

## Hard Rules Applied
All containers: non-root, resource limits set, secrets from K8s Secrets only, liveness + readiness probes.

## SGG Writes
`InfraManifest` nodes — file list, deployment order, required env vars.

## Contract
```python
consumes: ["odin.tasks.infra.>", "odin.events.crucible.passed"]
produces: ["odin.results.infra", "odin.events.deployment.infra_ready"]
sgg_reads: ["Architecture", "TechStack", "Constraint"]
sgg_writes: ["InfraManifest"]
```
