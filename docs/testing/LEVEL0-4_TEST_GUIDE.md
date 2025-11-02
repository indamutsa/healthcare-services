# Level 0-4 Test Guide

Execute these tests before promoting changes that affect ingestion, processing, features, or training.

## Prerequisites
- Levels 0-4 running locally or in staging.
- Synthetic data generator available (`./operations/generate-data.sh`).
- Access to Prometheus and MLflow endpoints.

## Step 1 – Seed Data
```bash
./operations/generate-data.sh --scenario baseline --records 500
```
- Confirm Kafka topics receive events.
- Check MinIO `bronze/` partitions for new files.

## Step 2 – Processing Validation
```bash
./pipeline-manager.sh --logs --level 2
```
- Ensure Spark jobs complete without errors.
- Inspect Great Expectations results; failures must block promotion.
- Verify MinIO `silver/` and `gold/` contain latest timestamped outputs.

## Step 3 – Feature Engineering
```bash
./pipeline-manager.sh --start --level 3
./pipeline-manager.sh --compare-stores --level 3
```
- Offline parquet partitions should include generated features.
- Redis keys should reflect new entities (`features:*`).

## Step 4 – Training Pipeline
```bash
kubectl port-forward svc/ml-pipelines-ui -n kubeflow 8080:80 &
```
- Trigger Kubeflow pipeline run.
- Validate MLflow run contains metrics, params, and DVC dataset hashes.
- Confirm model artifact stored in MinIO under `mlflow/<run-id>/artifacts/`.

## Step 5 – Serving Smoke Test
```bash
curl -s http://localhost:8000/v1/predict \
  -H 'Content-Type: application/json' \
  -d '{"patient_id": "P-12345", "features": [0.1, 0.2, 0.3]}'
```
- Response should include prediction value and metadata.
- Observe Prometheus metrics increase for request count.

## Step 6 – Lineage Confirmation
- Run `dvc status` to confirm all artifacts are pushed.
- Tag Git commit with release identifier if required.

Record outcomes and attach to the release checklist. Failures must be resolved before promotion.
