# Message Flow Reference

This reference tracks asynchronous interactions across platform services. Use it when debugging event pipelines or planning new consumers.

## Ingestion Events
- Clinical Gateway → Kafka `clinical-events`
  - Payload includes patient identifiers, visit context, and event payload.
  - Metadata: `correlation_id`, `source_system`, `schema_version`.
- Lab Processor → Kafka `lab-results`
  - Validates payloads, enriches units, and flags anomalies before publish.
- IBM MQ Bridge → Kafka topics listed in `queue-design.md`.

## Processing Events
- Spark Structured Streaming jobs emit checkpoint updates to `processing-metrics` topic for monitoring.
- Great Expectations pushes validation results to Redis `validation:events` for dashboard summaries.
- Bronze → Silver job writes run metadata to MinIO `metadata/bronze_to_silver/<timestamp>.json`.

## Feature Engineering Events
- Feature service publishes sync status to Redis `features:sync:<feature_group>` keys.
- Offline feature builds push completion events to `features-offline-status` Kafka topic consumed by Airflow.

## ML Pipeline Events
- Kubeflow pipeline success/failure posts to `ml-pipeline-events` topic with MLflow run IDs.
- KServe inference emits request/response metrics to Prometheus via scraping endpoints.
- FastAPI fallback API logs prediction traces to OpenSearch.

## Observability & Alerts
- EvidentlyAI drift alerts propagate to Alertmanager and create incidents referencing `docs/runbooks/handling_drift.md`.
- Prometheus alert rules tie into `docs/runbooks/incident_response.md` for on-call guidance.

Always update this document when topics, keys, or side-channel events change so debugging stays reliable.
