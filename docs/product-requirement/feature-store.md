# Feature Store Requirements

This document summarizes business and technical expectations for the dual-store feature system.

## Objectives
- Provide reliable feature access for offline experimentation and online serving.
- Guarantee lineage and reproducibility for every feature value.
- Detect and respond to feature drift before it impacts patient safety.

## Offline Store (MinIO)
- Format: Parquet, partitioned by `feature_group/date`.
- Refresh cadence: Hourly batches with backfill support.
- Metadata: DVC commit per batch capturing source dataset hashes and job IDs.
- Access: Spark SQL, Kubeflow pipeline components, analytics notebooks.

## Online Store (Redis)
- Keys: `features:<feature_group>:<entity_id>`.
- Sync Process: Airflow DAG runs after each offline job to publish deltas.
- TTL: Configurable per group (default 24 hours); alerts trigger when freshness SLA violated.
- Access: FastAPI and KServe predictors via Redis client libraries.

## Quality Gates
- `--compare-stores` CLI command ensures offline/online parity before deployment.
- Great Expectations tests run on feature datasets to validate schema and distributions.
- EvidentlyAI monitors top features for drift and raises Alertmanager notifications.

## Compliance & Audit
- Feature definitions stored alongside GitOps manifests.
- All updates require change records linking DVC hashes, MLflow runs, and approval notes.
- Access logs aggregated in OpenSearch for audit reports.

Revisit these requirements when adding new feature groups or adjusting SLAs.
