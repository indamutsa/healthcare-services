# Phase 2 – Kubeflow Migration

Goal: Move training pipelines from ad-hoc scripts to Kubeflow Pipelines with full MLflow lineage.

## Tasks
- Define pipeline components for data prep, feature retrieval, training, evaluation, and registration.
- Integrate MLflow tracking within each component; propagate DVC dataset hashes.
- Provision Kubeflow Pipelines UI with OIDC and Istio policies.
- Mirror Airflow DAG triggers to launch Kubeflow runs via REST API.

## Validation Checklist
- Sample pipeline completes end-to-end and registers a model in MLflow.
- Pipeline artifacts stored in MinIO under `mlflow/` buckets with correct metadata.
- Retry and caching features enabled for long-running steps.
- Observability: Prometheus metrics recorded for pipeline duration and step success.

## Deliverables
- Updated runbooks (`docs/runbooks/kubeflow-training-pipeline.md`).
- Reference pipeline definition stored under `orchestration/kubeflow/`.
- Change management ticket with validation evidence.

Mark this phase complete when Kubeflow handles all training workloads previously executed manually or via Airflow scripts.
