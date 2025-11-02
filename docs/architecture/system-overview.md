# System Overview

The Clinical Trials MLOps Platform delivers regulated ML capabilities through eight incremental levels. This overview connects business needs to technical responsibilities.

## Platform Snapshot
- **Clinical focus** – Supports ingestion of trial data, lab results, and adverse event streams.
- **Automation** – Drift detection → retraining → promotion loop is observable and auditable.
- **Compliance posture** – HIPAA-aligned controls, immutable lineage, and disaster recovery playbooks.

## Layered Stack
```
Level 7-8  ────────┐  Platform & Security automation (ArgoCD, Istio, Argo Rollouts, scanning)
Level 6    ───────┤  Observability (Prometheus, Grafana, OpenSearch, EvidentlyAI)
Level 5    ───────┤  Orchestration (Airflow, Kubeflow Pipelines integrations)
Level 4    ───────┤  ML Pipeline (Training jobs, MLflow, KServe/FastAPI serving)
Level 3    ───────┤  Feature Engineering (offline parquet, online Redis)
Level 2    ───────┤  Data Processing (Spark transformations, data quality)
Level 1    ───────┤  Data Ingestion (IBM MQ bridge, Clinical Gateway, Lab Processor)
Level 0    ───────┘  Infrastructure (MinIO, PostgreSQL, Redis, Kafka, DVC remote)
```

## Operational Highlights
- `pipeline-manager.sh` orchestrates Docker Compose profiles per level without launching browsers automatically.
- All data artifacts (bronze/silver/gold/features/models) carry DVC hashes for reproducibility.
- ArgoCD keeps Kubernetes clusters in sync with declarative configs; port-forwarding is manual to respect security policies.

## Runtime Responsibilities
- **SRE / Platform**: maintain Levels 0, 6, 7, 8 and ensure observability + rollout guardrails.
- **Data Engineering**: own Levels 1-3 with automated validation and backfill utilities.
- **ML Engineering**: drive Levels 3-5, manage Kubeflow pipelines, MLflow registries, and serving endpoints.
- **Security & Compliance**: validate Level 8 controls, review audit logs, coordinate penetration exercises.

## Interacting with the Stack
- Use CLI commands documented in `docs/manage-pipeline/` to start/stop levels.
- Access dashboards via manual port-forwarding; do not rely on scripts that open browser windows.
- Review runbooks before responding to incidents or drift alerts.

Keep this overview accurate as services evolve or responsibilities shift.
