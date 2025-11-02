# Deployment Process Overview

This document summarizes how we promote changes across the eight levels according to `.codex/AGENTS.md`.

## Promotion Workflow
1. **Plan** – Align planned changes with the roadmap in `README.md` and update relevant docs.
2. **Develop** – Work in feature branches, run level-specific tests locally, capture DVC lineage.
3. **Review** – Submit PRs referencing affected levels and attach validation evidence.
4. **Stage** – Use GitOps staging environment driven by ArgoCD; run soaking tests and drift simulations.
5. **Promote** – Merge to `main`, trigger ArgoCD sync, monitor Argo Rollouts canaries.
6. **Verify** – Confirm Prometheus SLO targets, EvidentlyAI drift baselines, and DVC lineage snapshots.

## Environment Mapping
| Environment | Purpose | GitOps Branch | Notes |
|-------------|---------|---------------|-------|
| `dev` | Experimentation, smoke testing | `feature/*` | Fast iteration, no SLAs |
| `staging` | Integration, validation | `staging` | Mirrors production scale |
| `prod` | Regulated workloads | `main` | Requires change ticket + approval |

## Automation Hooks
- CI runs unit/integration tests and static analysis (Bandit, Snyk, Trivy).
- CD relies on ArgoCD with app-of-apps pattern for each level.
- Alertmanager integrates with on-call rotations to gate promotions if incidents are open.

## Rollback Strategy
- Use Argo Rollouts to revert to previous ReplicaSets within five minutes of issue detection.
- Restore data snapshots from DVC/MinIO for data regressions.
- Follow `docs/runbooks/automated-deployment-incident-response.md` when issues happen mid-rollout.

Always update this document when deployment or promotion processes change.
