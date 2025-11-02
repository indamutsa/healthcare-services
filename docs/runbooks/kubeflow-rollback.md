# Runbook: Kubeflow Rollback

**Audience**: Platform Engineers, ML Engineers  
**Purpose**: Restore Kubeflow pipelines to a known-good state after faulty deployments.

## Triggers
- Pipeline runs consistently failing after manifest updates.
- Controller or UI instability traced to recent GitOps sync.
- Compliance request to revert to previous configuration.

## Steps
1. **Assess Impact**
   - Check ArgoCD history for recent application revisions.
   - Identify affected namespaces and components.

2. **Select Target Revision**
   - In ArgoCD UI/CLI, locate previous healthy revision (`argocd app history kubeflow`).
   - Note revision ID and associated Git commit.

3. **Rollback via ArgoCD**
   ```bash
   argocd app rollback kubeflow <revision>
   ```
   - Monitor sync status until healthy.

4. **Validate**
   - `kubectl get pods -n kubeflow` (all pods should be Running).
   - Launch sample pipeline run to confirm functionality.
   - Check MLflow integration remains intact.

5. **Communicate**
   - Notify stakeholders about rollback completion.
   - Pause further deployments until root cause identified.

## Post-Rollback Tasks
- Create incident report detailing failure, rollback steps, and mitigation plan.
- Update GitOps repo to revert problematic changes or add fixes.
- Review automated tests to prevent recurrence.

Escalate to platform on-call if rollback fails or introduces new instability.
