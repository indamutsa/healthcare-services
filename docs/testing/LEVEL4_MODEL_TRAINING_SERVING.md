# Level 4 Model Training & Serving Tests

Use this test plan after modifying Kubeflow pipelines, MLflow integrations, or serving endpoints.

## 1. Pipeline Execution
- Launch Kubeflow pipeline run (`training-default` template).
- Confirm each component succeeds and writes logs to OpenSearch.
- Capture pipeline run ID for traceability.

## 2. MLflow Verification
- Check MLflow UI for run metadata: parameters, metrics, artifacts.
- Ensure tags `dvc_hash`, `dataset_version`, and `model_family` exist.
- Download model artifact and validate signature compatibility with serving runtime.

## 3. Artifact Storage
- Validate model files in MinIO `mlflow/<run-id>/artifacts/model/`.
- Run checksum comparison against expected size and format.

## 4. KServe Deployment
- Update staging InferenceService manifest with new `storageUri`.
- Monitor Argo Rollouts canary; ensure success threshold achieved.
- Verify Prometheus metrics `kserve_request_count` and `latency_p95` update.

## 5. Functional Smoke Test
```bash
curl -s http://localhost:8000/v1/predict \
  -H 'Content-Type: application/json' \
  -d '{"patient_id": "P-20001", "features": [0.7, 0.4, 0.2]}' | jq
```
- Response should include prediction value, version, and correlation ID.
- Repeat with edge-case payloads to exercise validation.

## 6. Drift & Retraining Trigger
- Inject synthetic drift via EvidentlyAI playground or data generator.
- Ensure Alertmanager raises notification and Airflow DAG queues retraining.
- Confirm new MLflow run references the drift event ID.

## 7. Rollback Drill
- Trigger rollback in Argo Rollouts and confirm switch to previous revision <5 minutes.
- Validate clients continue receiving successful predictions.

Document all results, including links to pipeline runs, MLflow runs, and Grafana panels, before sign-off.
