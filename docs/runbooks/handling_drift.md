# Runbook: Handling Model Drift

**Audience**: ML Engineers, SRE, Data Scientists  
**Trigger**: EvidentlyAI raises a drift alert routed through Alertmanager.

## Immediate Actions
1. Acknowledge alert in incident channel; assign response leader.
2. Identify affected model, version, and environment from alert payload.
3. Review EvidentlyAI dashboard for impacted features and drift magnitude.

## Decision Tree
- **Minor Drift (< threshold)**: Continue monitoring, schedule retraining if trend persists.
- **Major Drift (≥ threshold)**: Proceed with automated retraining workflow.

## Automated Workflow
1. Confirm Airflow DAG `drift_retraining` is queued or running.
2. Validate Kubeflow pipeline execution; note run ID.
3. Review MLflow metrics for candidate model; ensure performance meets acceptance criteria.
4. Create GitOps PR for deployment if automation does not auto-generate one.

## Manual Overrides
- If automation fails, trigger Kubeflow pipeline manually with latest datasets.
- Evaluate model manually; document findings before approving deployment.
- Use Argo Rollouts to deploy with extended canary window if necessary.

## Validation Checklist
- Updated model passes regression tests and drift-specific validation.
- Prometheus metrics normalize within expected thresholds.
- EvidentlyAI resets baseline or acknowledges mitigation.

## Post-Incident Tasks
- Update incident record with root cause and corrective actions.
- Review feature drift patterns for preventative measures.
- Update this runbook if new tooling or thresholds change.
