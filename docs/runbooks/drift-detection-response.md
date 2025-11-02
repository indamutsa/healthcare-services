# Runbook: Drift Detection Response

**Audience**: ML Engineers, SRE, Data Scientists  
**Trigger**: Alertmanager notification from EvidentlyAI drift monitors.

## Triage Checklist
1. Confirm alert details: model name, environment, feature(s) impacted.
2. Check Grafana dashboard for correlated metrics (latency, error rate).
3. Review recent deployments or data changes.

## Response Steps
1. Acknowledge alert and create incident ticket referencing drift event ID.
2. Evaluate severity:
   - If drift < warning threshold → continue monitoring.
   - If drift ≥ critical threshold → initiate retraining workflow (manual or automated).
3. Notify stakeholders (data science, clinical oversight) about impact assessment.

## Investigation
- Compare baseline vs. current distributions in EvidentlyAI.
- Inspect data freshness and schema changes via Great Expectations reports.
- Validate feature parity between offline and online stores.

## Mitigation
- Trigger `drift_retraining` Airflow DAG or manual Kubeflow run.
- If predictions degrade severely, consider rolling back to previous model version using Argo Rollouts.

## Post-Resolution
- Update incident ticket with root cause, mitigation, and verification results.
- Adjust alert thresholds or baseline windows if necessary.
- Document lessons learned and update automation playbooks.

Keep this runbook synchronized with Alertmanager routing rules and automation behaviors.
