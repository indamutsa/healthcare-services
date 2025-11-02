# Enterprise Components Test Guide

This guide aggregates validation steps for each platform level. Use it during pre-release testing or incident retrospectives.

## Level 0 – Infrastructure
- Verify MinIO, PostgreSQL, Redis, Kafka containers are healthy: `./pipeline-manager.sh --health-check --level 0`.
- Run MinIO smoke test by uploading and retrieving a sample object via `aws s3 cp`.
- Confirm Redis readiness with `redis-cli PING`.

## Level 1 – Data Ingestion
- Post sample payloads to Clinical Gateway and Lab Processor endpoints; expect `202 Accepted`.
- Inspect Kafka topics with `kafkacat` or Kafka UI (opened manually) to ensure messages arrive.
- Check DLQ topics remain empty under normal load.

## Level 2 – Data Processing
- Trigger Spark streaming job and confirm bronze→silver→gold partitions are written in MinIO.
- Validate Great Expectations reports for latest batch; results should be accessible via CLI.
- Ensure DVC commits are generated and pushed for each partition.

## Level 3 – Feature Engineering
- Run feature pipelines and confirm offline parquet files plus Redis keys are updated.
- Execute `./pipeline-manager.sh --compare-stores --level 3` to validate online/offline parity.
- Review Grafana feature freshness dashboard after run.

## Level 4 – ML Pipeline
- Launch Kubeflow training pipeline; verify MLflow run contains metrics, params, and DVC tags.
- Validate model artifact availability in MinIO.
- Run regression tests hitting FastAPI/KServe endpoints using synthetic data.

## Level 5 – Orchestration
- Simulate EvidentlyAI drift notification and watch Airflow DAG trigger retraining pipeline.
- Ensure approval tasks appear in change management workflow before deployment.

## Level 6 – Observability
- Confirm Prometheus scrapes all service metrics and Grafana dashboards load successfully.
- Trigger alert rules (threshold-based tests) and verify Alertmanager routing.
- Validate EvidentlyAI dashboards show baseline vs. production comparisons.

## Level 7 – Platform
- Review ArgoCD sync status for each application; no out-of-sync resources.
- Execute Argo Rollouts canary on a staging service; ensure automated rollback criteria work.

## Level 8 – Security (Planned)
- Placeholder until tooling is live. Prepare penetration rehearsal checklist and vulnerability scan baselines.

Record results in the release checklist and attach evidence (logs, screenshots, hashes) as required by compliance.
