# Troubleshooting: Common Issues

Quick reference for recurring problems across the platform.

## Ingestion
- **Symptom**: HTTP 500 from Clinical Gateway  
  - Check service logs for schema validation errors.  
  - Ensure Kafka brokers reachable; review DLQ for failed messages.
- **Symptom**: No data in MinIO bronze  
  - Verify ingestion containers running.  
  - Confirm DVC remote accessible; rerun ingestion script if necessary.

## Processing
- **Symptom**: Spark job stuck in `ACCEPTED` state  
  - Inspect cluster resources; increase executor quota.  
  - Review `spark-event-logs` for stage failures.
- **Symptom**: Great Expectations failures blocking promotion  
  - Compare schema versions; update expectation suite if change approved.  
  - Validate source data quality; contact upstream system owners.

## Feature Store
- **Symptom**: Redis keys missing or stale  
  - Check feature sync DAG status in Airflow.  
  - Run `./pipeline-manager.sh --compare-stores --level 3`.

## ML Pipeline
- **Symptom**: Kubeflow run fails with permission error  
  - Confirm service account secrets and RBAC policies.  
  - Resync GitOps application if manifests drift.
- **Symptom**: MLflow artifact upload fails  
  - Verify MinIO credentials and bucket policies.  
  - Confirm network route between pipeline pods and MinIO.

## Serving
- **Symptom**: Increased error rate on `/v1/predict`  
  - Check KServe pod logs; validate model loaded successfully.  
  - Ensure Redis latency within SLA; warm caches if needed.
- **Symptom**: Argo Rollouts stuck in paused state  
  - Review analysis template results; adjust thresholds or fix regressions.  
  - Manually promote or abort after remediation.

## Observability
- **Symptom**: Missing metrics in Grafana  
  - Confirm Prometheus scrape targets healthy.  
  - Resync dashboards from Git if queries changed.
- **Symptom**: No drift reports in EvidentlyAI  
  - Check data feeds; ensure baseline scheduling active.  
  - Validate API keys and storage backends.

Address issues using relevant runbooks and update this list as new patterns emerge.
