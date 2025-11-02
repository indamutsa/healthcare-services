# Runbook: Automated Retraining Workflow

**Audience**: ML Engineers, Platform Engineers  
**Purpose**: Operate and troubleshoot the drift-driven retraining pipeline spanning Airflow and Kubeflow.

## Workflow Overview
1. EvidentlyAI detects drift and emits alert.
2. Alertmanager triggers Airflow DAG `drift_retraining`.
3. DAG validates context, gathers dataset hashes, and invokes Kubeflow pipeline.
4. Kubeflow run trains model, logs to MLflow, and updates MinIO artifacts.
5. Automation opens GitOps PR for deployment with validation summary.

## Health Checks
- Airflow DAG status: `airflow dags state drift_retraining <date>` or UI.
- Kubeflow run state: check via UI or `kubectl get runs -n kubeflow`.
- MLflow run completeness: ensure metrics and artifacts exist.
- Change request creation: verify PR generated with correct metadata.

## Troubleshooting
- **Airflow task failure**: Inspect logs; confirm service accounts have permissions.
- **Kubeflow pipeline failure**: Review component logs and resource quotas.
- **Missing PR**: Ensure automation webhook configured; create manual PR referencing MLflow run.
- **Stale dataset hash**: Re-run DVC sync and update DAG configuration.

## Manual Intervention
- Pause DAG schedule if automation causes repeated failures.
- Trigger retraining manually using parameters from alert payload.
- Update baseline thresholds in EvidentlyAI if drift considered acceptable.

## Post-Retraining
- Validate deployment using test plan `docs/testing/LEVEL4_MODEL_TRAINING_SERVING.md`.
- Reset EvidentlyAI baseline with latest dataset.
- Document outcome in incident/change records.

Keep this runbook current with DAG changes and automation enhancements.
