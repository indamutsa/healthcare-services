# Airflow Setup Guide

Airflow orchestrates data processing and retraining from Level 5 onward. Follow these steps to configure it.

## Local Setup
```bash
./pipeline-manager.sh --start --level 5
```
- Webserver: `http://localhost:8085`
- Credentials: `admin / admin`
- DAGS directory: `orchestration/airflow/dags`

## Production Setup
- Deploy via Helm chart managed by ArgoCD.
- Configure PostgreSQL backend with HA settings.
- Use Celery Executor with Redis or RabbitMQ.
- Enable DAG serialization and RBAC UI.

## Integration Points
- Triggers Kubeflow Pipelines via REST when EvidentlyAI signals drift.
- Reads/writes DVC metadata for retraining lineage.
- Publishes DAG run metrics to Prometheus exporter.

## Security & Compliance
- Enforce SSO login (e.g., Okta) and map roles to teams.
- Enable audit logs and forward to OpenSearch.
- Store connections/secrets via Airflow's secrets backend (e.g., HashiCorp Vault).

Update this guide when DAG locations, executors, or security requirements change.
