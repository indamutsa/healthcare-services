# Complete Architecture Summary

This summary provides a cross-level view of the Clinical Trials MLOps Platform for product and engineering leaders.

## Level Snapshot
| Level | Capability | Highlights |
|-------|------------|------------|
| 0 | Infrastructure | MinIO object storage, PostgreSQL metadata DBs, Redis cache, Kafka streaming backbone, DVC remote |
| 1 | Data Ingestion | IBM MQ bridge, Clinical Gateway REST API, Lab Processor, schema validation, DLQ routing |
| 2 | Data Processing | Spark streaming/batch, Great Expectations, bronze→silver→gold promotion, DVC lineage |
| 3 | Feature Engineering | Feature service, offline parquet, Redis online store, freshness monitoring |
| 4 | ML Pipeline | Kubeflow pipelines, MLflow tracking, model packaging, DVC-tagged artifacts |
| 5 | Orchestration | Airflow DAGs, automated retraining triggers, approval workflows |
| 6 | Observability | Prometheus, Grafana, EvidentlyAI, OpenSearch, Alertmanager integrations |
| 7 | Platform | ArgoCD GitOps, Istio mTLS, Argo Rollouts progressive delivery |
| 8 | Security | Continuous scanning, penetration rehearsal, compliance reporting (roadmap) |

## Data & Model Flow
1. External systems publish events via Clinical Gateway or IBM MQ bridge.
2. Kafka distributes events to ingestion services which write bronze data to MinIO with DVC tags.
3. Spark jobs promote data to silver/gold tiers enforced by Great Expectations.
4. Feature pipelines build offline partitions and sync online caches in Redis.
5. Kubeflow trains models; MLflow captures metadata; artifacts stored in MinIO.
6. KServe serves models with FastAPI fallback; Argo Rollouts manages rollouts.
7. Observability stack monitors metrics, logs, drift; automation loop handles retraining.

## Governance & Compliance
- GitOps PRs required for infrastructure and application changes.
- DVC + MLflow records provide full lineage required for audits.
- Security tooling continuously scans code, containers, and runtime environments.

## Roadmap Focus
- Finalize migration of Levels 4-6 to Kubernetes-first workflows.
- Expand Level 7 adoption across environments and integrate with security policies.
- Launch Level 8 automation for vulnerability management and penetration testing.

This document should remain synchronized with the implementation status in `.codex/AGENTS.md`.
