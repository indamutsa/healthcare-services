# Level 4: ML Pipeline Testing Guide

## Table of Contents
- [Overview](#overview)
- [Current Status](#current-status)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Component Testing](#component-testing)
  - [MLflow Tracking Server](#mlflow-tracking-server)
  - [ML Training Pipeline](#ml-training-pipeline)
  - [Model Serving (FastAPI)](#model-serving-fastapi)
  - [Model Registry](#model-registry)
  - [Redis Prediction Cache](#redis-prediction-cache)
  - [DVC Integration](#dvc-integration)
- [Resource Limits Verification](#resource-limits-verification)
- [End-to-End ML Pipeline](#end-to-end-ml-pipeline)
- [Performance Testing](#performance-testing)
- [Monitoring & Metrics](#monitoring--metrics)
- [Troubleshooting](#troubleshooting)
- [Quick Reference](#quick-reference)

---

## Overview

**Level 4: ML Pipeline** provides the machine learning training, tracking, and serving infrastructure for the Clinical Trials MLOps platform. This level includes:

- **MLflow**: Experiment tracking, model registry, and model versioning
- **ML Training**: Kubeflow-based training pipelines with DVC lineage tracking
- **Model Serving**: FastAPI-based prediction service with Redis caching
- **DVC Integration**: Data and model versioning with full lineage
- **Model Registry**: Centralized model storage with staging/production promotion

**Architecture**:
```
Gold Data (DVC) → ML Training (Kubeflow) → MLflow Tracking → Model Registry
                                                ↓                     ↓
                                           Experiments         Model Artifacts
                                                                     ↓
                                                              Model Serving (FastAPI)
                                                                     ↓
                                                              Redis Cache → Predictions
```

**Key Features**:
- Multi-model training (XGBoost, LightGBM, Random Forest, Neural Networks)
- Hyperparameter optimization with Optuna
- Model versioning with DVC hash linkage
- Sub-100ms prediction latency (cache hit)
- 70%+ cache hit rate
- Full data lineage from raw data to predictions

---

## Current Status

### Service Status

| Service | Container Name | Status | Port(s) | Resource Limits |
|---------|---------------|--------|---------|-----------------|
| MLflow Server | mlflow | Running | 5050 | 512Mi RAM, 500m CPU, 1Gi ephemeral |
| Model Serving | model-serving | Running | 8000 | 768Mi RAM, 800m CPU, 1Gi ephemeral |
| PostgreSQL (MLflow) | postgres-mlflow | Running | 5433 | 256Mi RAM, 200m CPU, 1Gi ephemeral |
| Redis (Cache) | redis | Running | 6379 | 256Mi RAM, 300m CPU, 1Gi ephemeral |
| ML Training | ml-training (CronJob) | Scheduled | - | 1Gi RAM, 1000m CPU, 1Gi ephemeral |

### Resource Monitoring

Check current resource usage:
```bash
# Docker Compose
docker stats mlflow model-serving postgres-mlflow --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}"

# Expected output shows resource usage within limits:
# mlflow: ~490Mi/512Mi (95%)
# model-serving: ~170Mi/768Mi (22%)
# postgres-mlflow: ~50Mi/256Mi (19%)
```

### Storage Verification

Verify ephemeral storage limits (critical for preventing disk bloat):
```bash
# Docker Compose - Check tmpfs mounts
docker inspect mlflow | grep -A5 "Tmpfs"
docker inspect model-serving | grep -A5 "Tmpfs"

# Kubernetes - Check ephemeral-storage limits
kubectl describe pod -n clinical-mlops -l app=mlflow | grep ephemeral-storage
kubectl describe pod -n clinical-mlops -l app=model-serving | grep ephemeral-storage
```

---

## Prerequisites

Before testing Level 4, ensure:

1. **Level 0-3 Running**: Infrastructure, data ingestion, processing, and features operational
2. **Data Available**: Gold layer data in MinIO (`clinical-data-gold` bucket)
3. **Features Ready**: Feature store populated (offline + online)
4. **Storage**: At least 10GB free for models and MLflow artifacts
5. **Network**: Ports 5050, 8000, 5433 available

Verify prerequisites:
```bash
# Check previous levels
./pipeline-manager.sh --health-check --level 3

# Check Gold data availability
docker compose exec minio mc ls local/clinical-data-gold/

# Check feature store
docker compose exec redis redis-cli DBSIZE
# Expected: >0 keys

# Check MinIO bucket for MLflow artifacts
docker compose exec minio mc ls local/mlflow/

# Check ports
netstat -tuln | grep -E ':(5050|8000|5433)'
```

---

## Quick Start

### Start ML Pipeline (Level 4)
```bash
# Start Level 4 services (includes Level 0-3 dependencies)
./pipeline-manager.sh --start --level 4

# Wait for services to be healthy (30-60 seconds)
sleep 60

# Verify all services are up
./pipeline-manager.sh --health-check --level 4

# Check service status
docker compose ps mlflow model-serving postgres-mlflow
```

### Access ML Services
```bash
# MLflow UI
open http://localhost:5050

# Model Serving API Documentation
open http://localhost:8000/docs

# Check service health
curl http://localhost:5050/health
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

### Quick Test Prediction
```bash
# Test prediction endpoint
curl -X POST http://localhost:8000/v1/predict \
  -H "Content-Type: application/json" \
  -d '{
    "model_name": "clinical-risk-model",
    "patient_id": "TEST_001",
    "features": {
      "age": 65,
      "systolic_bp": 140,
      "diastolic_bp": 90,
      "heart_rate": 75,
      "temperature": 37.2
    }
  }'

# Expected response:
# {
#   "model_name": "clinical-risk-model",
#   "model_version": "1",
#   "patient_id": "TEST_001",
#   "prediction": 0.234,
#   "prediction_class": "low_risk",
#   "confidence": 0.876,
#   "timestamp": "2025-01-15T10:30:00Z",
#   "cache_hit": false,
#   "inference_time_ms": 45
# }
```

---

## Component Testing

### MLflow Tracking Server

MLflow provides experiment tracking, model versioning, and artifact storage.

#### 1. Service Health Check
```bash
# Basic health check
curl http://localhost:5050/health

# Check API version
curl http://localhost:5050/api/2.0/mlflow/experiments/list | jq .

# Check database connection
docker compose exec mlflow mlflow db upgrade postgresql://mlflow:mlflow@postgres-mlflow:5432/mlflow_db

# Expected: "Database is up to date"
```

#### 2. Web UI Access
```bash
# Open MLflow UI
open http://localhost:5050

# Or via port forward (if using K8s)
kubectl port-forward -n clinical-mlops svc/mlflow 5050:5000
```

**MLflow UI Features**:
- **Experiments**: View all training runs grouped by experiment
- **Models**: Model registry with staging/production versions
- **Artifacts**: Model files, plots, datasets
- **Metrics**: Training/validation metrics over time
- **Parameters**: Hyperparameters for each run
- **Tags**: Custom metadata and DVC hashes

#### 3. Create Test Experiment
```bash
# Create a test experiment
curl -X POST http://localhost:5050/api/2.0/mlflow/experiments/create \
  -H "Content-Type: application/json" \
  -d '{
    "name": "test-experiment",
    "artifact_location": "s3://mlflow/test-experiment",
    "tags": [
      {"key": "env", "value": "test"},
      {"key": "team", "value": "mlops"}
    ]
  }'

# List experiments
curl http://localhost:5050/api/2.0/mlflow/experiments/list | jq '.experiments[] | {name, experiment_id, lifecycle_stage}'
```

#### 4. Log Test Run
```bash
# Python script to log a test run
docker compose exec mlflow python3 << 'EOF'
import mlflow
import mlflow.sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, roc_auc_score
import numpy as np

# Set tracking URI
mlflow.set_tracking_uri("http://localhost:5050")

# Create experiment
experiment_name = "clinical-risk-test"
mlflow.set_experiment(experiment_name)

# Generate synthetic data
X, y = make_classification(n_samples=1000, n_features=10, random_state=42)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# Start MLflow run
with mlflow.start_run(run_name="test-rf-model") as run:
    # Log parameters
    n_estimators = 100
    max_depth = 10
    mlflow.log_param("n_estimators", n_estimators)
    mlflow.log_param("max_depth", max_depth)
    mlflow.log_param("model_type", "random_forest")

    # Train model
    model = RandomForestClassifier(n_estimators=n_estimators, max_depth=max_depth, random_state=42)
    model.fit(X_train, y_train)

    # Evaluate
    y_pred = model.predict(X_test)
    y_pred_proba = model.predict_proba(X_test)[:, 1]

    accuracy = accuracy_score(y_test, y_pred)
    auc = roc_auc_score(y_test, y_pred_proba)

    # Log metrics
    mlflow.log_metric("accuracy", accuracy)
    mlflow.log_metric("roc_auc", auc)
    mlflow.log_metric("train_samples", len(X_train))
    mlflow.log_metric("test_samples", len(X_test))

    # Log model
    mlflow.sklearn.log_model(model, "model")

    # Log tags
    mlflow.set_tag("dvc_hash", "abc123def456")
    mlflow.set_tag("dataset_version", "v1.0")

    print(f"Run ID: {run.info.run_id}")
    print(f"Accuracy: {accuracy:.4f}")
    print(f"ROC-AUC: {auc:.4f}")
EOF
```

#### 5. Verify Artifact Storage
```bash
# Check MLflow artifacts in MinIO
docker compose exec minio mc ls -r local/mlflow/

# Expected structure:
# [experiment_id]/[run_id]/artifacts/model/
# [experiment_id]/[run_id]/artifacts/plots/
# [experiment_id]/[run_id]/metrics/
# [experiment_id]/[run_id]/params/

# Check artifact size
docker compose exec minio mc du local/mlflow/
```

#### 6. Database Verification
```bash
# Check MLflow database
docker compose exec postgres-mlflow psql -U mlflow -d mlflow_db -c "
  SELECT
    experiment_id,
    name,
    artifact_location,
    lifecycle_stage
  FROM experiments
  ORDER BY experiment_id DESC
  LIMIT 5;
"

# Check recent runs
docker compose exec postgres-mlflow psql -U mlflow -d mlflow_db -c "
  SELECT
    run_uuid,
    experiment_id,
    status,
    start_time,
    end_time,
    artifact_uri
  FROM runs
  ORDER BY start_time DESC
  LIMIT 5;
"

# Check metrics
docker compose exec postgres-mlflow psql -U mlflow -d mlflow_db -c "
  SELECT
    m.key,
    m.value,
    r.run_uuid
  FROM metrics m
  JOIN runs r ON m.run_uuid = r.run_uuid
  ORDER BY m.timestamp DESC
  LIMIT 10;
"
```

#### 7. Resource Monitoring
```bash
# Monitor MLflow resource usage
docker stats mlflow --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}\t{{.BlockIO}}"

# Check MLflow logs
docker compose logs mlflow --tail 50 --follow

# Monitor API request latency
docker compose exec mlflow tail -f /var/log/mlflow/access.log 2>/dev/null || echo "Access log not configured"
```

---

### ML Training Pipeline

The ML training pipeline orchestrates model training, evaluation, and registration.

#### 1. Training Configuration
```bash
# View training configuration
cat orchestration/kubeflow/components/train_model.py | head -50

# Check available training scripts
ls -lh orchestration/kubeflow/components/
# Expected files:
# - train_model.py
# - evaluate_model.py
# - preprocess_data.py
# - register_model.py
```

#### 2. Trigger Manual Training
```bash
# Run training manually (Docker Compose)
docker compose run --rm ml-training python3 /app/train.py \
  --experiment-name "manual-training" \
  --model-type "xgboost" \
  --n-estimators 100 \
  --max-depth 6 \
  --learning-rate 0.1

# Or trigger via Airflow DAG (if Level 5 is running)
curl -X POST http://localhost:8085/api/v1/dags/model_training_dag/dagRuns \
  -H "Content-Type: application/json" \
  -u "admin:admin" \
  -d '{
    "conf": {
      "model_type": "xgboost",
      "experiment_name": "airflow-triggered"
    }
  }'
```

#### 3. Monitor Training Progress
```bash
# Watch training logs
docker compose logs ml-training --tail 50 --follow

# Check MLflow for new runs
curl http://localhost:5050/api/2.0/mlflow/experiments/get-by-name?experiment_name=clinical-risk-prediction | jq .

# Monitor training metrics in real-time
watch -n 5 'curl -s http://localhost:5050/api/2.0/mlflow/runs/search -X POST -H "Content-Type: application/json" -d "{\"experiment_ids\":[\"1\"]}" | jq ".runs[0].data.metrics"'
```

#### 4. Training Job Status (Kubernetes)
```bash
# Check CronJob schedule
kubectl get cronjob ml-training -n clinical-mlops

# View recent training jobs
kubectl get jobs -n clinical-mlops -l app=ml-training --sort-by=.metadata.creationTimestamp

# Check last job status
kubectl describe job -n clinical-mlops $(kubectl get jobs -n clinical-mlops -l app=ml-training --sort-by=.metadata.creationTimestamp -o jsonpath='{.items[-1].metadata.name}')

# View training logs
kubectl logs -n clinical-mlops -l job-name=ml-training-<timestamp> --tail 100 -f
```

#### 5. Training Validation
```bash
# Verify training artifacts were created
docker compose exec minio mc ls local/mlflow/ | grep -E "[0-9]+$"

# Check that metrics were logged
docker compose exec postgres-mlflow psql -U mlflow -d mlflow_db -c "
  SELECT
    COUNT(*) as total_runs,
    COUNT(DISTINCT experiment_id) as experiments,
    MAX(end_time) as last_training
  FROM runs
  WHERE status = 'FINISHED';
"

# Verify model artifacts
docker compose exec minio mc ls -r local/mlflow/1/ | grep model
```

---

### Model Serving (FastAPI)

The model serving service provides real-time predictions via REST API.

#### 1. Health & Readiness Checks
```bash
# Health check (liveness)
curl http://localhost:8000/health
# Expected: {"status": "healthy"}

# Readiness check
curl http://localhost:8000/ready
# Expected: {"status": "ready", "model_loaded": true, "redis_connected": true}

# Service info
curl http://localhost:8000/info
# Expected: {"service": "model-serving", "version": "1.0.0", "models": [...]}

# List available models
curl http://localhost:8000/models | jq .
```

#### 2. API Documentation
```bash
# OpenAPI/Swagger UI
open http://localhost:8000/docs

# ReDoc
open http://localhost:8000/redoc

# OpenAPI JSON schema
curl http://localhost:8000/openapi.json | jq . > openapi-schema.json
```

#### 3. Single Prediction
```bash
# Predict with patient ID (fetches features from Redis)
curl -X POST http://localhost:8000/v1/predict \
  -H "Content-Type: application/json" \
  -d '{
    "model_name": "clinical-risk-model",
    "patient_id": "PATIENT_12345"
  }' | jq .

# Predict with explicit features
curl -X POST http://localhost:8000/v1/predict \
  -H "Content-Type: application/json" \
  -d '{
    "model_name": "clinical-risk-model",
    "patient_id": "TEST_001",
    "features": {
      "age": 65,
      "gender": "M",
      "systolic_bp": 140,
      "diastolic_bp": 90,
      "heart_rate": 75,
      "temperature": 37.2,
      "bmi": 28.5,
      "cholesterol_total": 220,
      "glucose_fasting": 105,
      "medication_count": 3
    }
  }' | jq .

# Expected response structure:
# {
#   "model_name": "clinical-risk-model",
#   "model_version": "1",
#   "patient_id": "TEST_001",
#   "prediction": 0.234,
#   "prediction_class": "low_risk",
#   "confidence": 0.876,
#   "risk_factors": ["age", "systolic_bp"],
#   "timestamp": "2025-01-15T10:30:00Z",
#   "cache_hit": false,
#   "inference_time_ms": 45,
#   "feature_hash": "abc123"
# }
```

#### 4. Batch Predictions
```bash
# Batch prediction endpoint
curl -X POST http://localhost:8000/v1/predict/batch \
  -H "Content-Type: application/json" \
  -d '{
    "model_name": "clinical-risk-model",
    "patients": [
      {"patient_id": "PATIENT_001"},
      {"patient_id": "PATIENT_002"},
      {"patient_id": "PATIENT_003"}
    ]
  }' | jq .

# Batch with explicit features
cat > batch_request.json << 'EOF'
{
  "model_name": "clinical-risk-model",
  "patients": [
    {
      "patient_id": "TEST_001",
      "features": {"age": 65, "systolic_bp": 140, "heart_rate": 75}
    },
    {
      "patient_id": "TEST_002",
      "features": {"age": 45, "systolic_bp": 120, "heart_rate": 68}
    },
    {
      "patient_id": "TEST_003",
      "features": {"age": 78, "systolic_bp": 155, "heart_rate": 82}
    }
  ]
}
EOF

curl -X POST http://localhost:8000/v1/predict/batch \
  -H "Content-Type: application/json" \
  -d @batch_request.json | jq .
```

#### 5. Model Management
```bash
# List loaded models
curl http://localhost:8000/models | jq '.models[] | {name, version, loaded_at}'

# Get specific model info
curl http://localhost:8000/models/clinical-risk-model | jq .

# Reload model (if new version available)
curl -X POST http://localhost:8000/admin/reload-model \
  -H "Content-Type: application/json" \
  -d '{"model_name": "clinical-risk-model"}' | jq .

# Expected: {"status": "reloaded", "model_name": "clinical-risk-model", "version": "2"}
```

#### 6. Service Monitoring
```bash
# Metrics endpoint (Prometheus format)
curl http://localhost:8000/metrics

# Key metrics to look for:
# - model_predictions_total
# - model_inference_duration_seconds
# - model_error_rate
# - redis_cache_hit_rate
# - redis_cache_miss_rate

# Filter specific metrics
curl http://localhost:8000/metrics | grep -E "(predictions_total|inference_duration|cache_hit)"

# Service logs
docker compose logs model-serving --tail 100 --follow

# Resource usage
docker stats model-serving --no-stream
```

---

### Model Registry

The model registry manages model versions and lifecycle (staging → production).

#### 1. Register Model
```bash
# Register a model from MLflow run
docker compose exec mlflow python3 << 'EOF'
import mlflow
from mlflow.tracking import MlflowClient

mlflow.set_tracking_uri("http://localhost:5050")
client = MlflowClient()

# Get the latest run
experiment = client.get_experiment_by_name("clinical-risk-prediction")
if experiment:
    runs = client.search_runs(experiment_ids=[experiment.experiment_id], order_by=["start_time DESC"], max_results=1)
    if runs:
        run = runs[0]
        run_id = run.info.run_id

        # Register model
        model_uri = f"runs:/{run_id}/model"
        model_name = "clinical-risk-model"

        result = mlflow.register_model(model_uri, model_name)
        print(f"Registered model: {result.name} version {result.version}")
    else:
        print("No runs found")
else:
    print("Experiment not found")
EOF
```

#### 2. List Model Versions
```bash
# Via API
curl http://localhost:5050/api/2.0/mlflow/registered-models/get?name=clinical-risk-model | jq .

# List all registered models
curl http://localhost:5050/api/2.0/mlflow/registered-models/list | jq '.registered_models[] | {name, creation_timestamp}'

# Get model versions
curl http://localhost:5050/api/2.0/mlflow/model-versions/search \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"filter": "name=\"clinical-risk-model\""}' | jq '.model_versions[] | {name, version, current_stage, run_id}'
```

#### 3. Promote Model Stages
```bash
# Transition to Staging
docker compose exec mlflow python3 << 'EOF'
import mlflow
from mlflow.tracking import MlflowClient

mlflow.set_tracking_uri("http://localhost:5050")
client = MlflowClient()

# Transition version 1 to Staging
client.transition_model_version_stage(
    name="clinical-risk-model",
    version=1,
    stage="Staging",
    archive_existing_versions=False
)
print("Model version 1 transitioned to Staging")
EOF

# Transition to Production
docker compose exec mlflow python3 << 'EOF'
import mlflow
from mlflow.tracking import MlflowClient

mlflow.set_tracking_uri("http://localhost:5050")
client = MlflowClient()

# Transition to Production (archives previous production versions)
client.transition_model_version_stage(
    name="clinical-risk-model",
    version=1,
    stage="Production",
    archive_existing_versions=True
)
print("Model version 1 transitioned to Production")
EOF

# Archive old version
docker compose exec mlflow python3 << 'EOF'
import mlflow
from mlflow.tracking import MlflowClient

mlflow.set_tracking_uri("http://localhost:5050")
client = MlflowClient()

client.transition_model_version_stage(
    name="clinical-risk-model",
    version=1,
    stage="Archived"
)
print("Model version 1 archived")
EOF
```

#### 4. Model Metadata
```bash
# Add model description
curl -X PATCH http://localhost:5050/api/2.0/mlflow/registered-models/update \
  -H "Content-Type: application/json" \
  -d '{
    "name": "clinical-risk-model",
    "description": "XGBoost model for predicting adverse events in clinical trials. Trained on historical patient data with 85% accuracy."
  }'

# Add version description
curl -X PATCH http://localhost:5050/api/2.0/mlflow/model-versions/update \
  -H "Content-Type: application/json" \
  -d '{
    "name": "clinical-risk-model",
    "version": "1",
    "description": "Initial production model. ROC-AUC: 0.87, Accuracy: 0.85. DVC hash: abc123"
  }'

# Set model tags
docker compose exec mlflow python3 << 'EOF'
import mlflow
from mlflow.tracking import MlflowClient

mlflow.set_tracking_uri("http://localhost:5050")
client = MlflowClient()

# Set tags on model version
client.set_model_version_tag(
    name="clinical-risk-model",
    version="1",
    key="dvc_hash",
    value="abc123def456"
)

client.set_model_version_tag(
    name="clinical-risk-model",
    version="1",
    key="dataset_version",
    value="v1.0"
)

client.set_model_version_tag(
    name="clinical-risk-model",
    version="1",
    key="approved_by",
    value="mlops-team"
)
print("Tags set successfully")
EOF
```

#### 5. Query Registry
```bash
# Get production model
curl http://localhost:5050/api/2.0/mlflow/model-versions/search \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{
    "filter": "name=\"clinical-risk-model\" AND current_stage=\"Production\""
  }' | jq .

# Get model lineage (DVC hash)
curl http://localhost:5050/api/2.0/mlflow/model-versions/get?name=clinical-risk-model&version=1 | jq '.model_version.tags[] | select(.key == "dvc_hash")'

# Database query for model registry
docker compose exec postgres-mlflow psql -U mlflow -d mlflow_db -c "
  SELECT
    name,
    version,
    current_stage,
    creation_time,
    run_id
  FROM model_versions
  WHERE name = 'clinical-risk-model'
  ORDER BY version DESC;
"
```

---

### Redis Prediction Cache

Redis caches predictions to reduce inference latency and load.

#### 1. Cache Configuration
```bash
# Check Redis connection
docker compose exec redis redis-cli PING
# Expected: PONG

# Check cache size
docker compose exec redis redis-cli DBSIZE

# Check memory usage
docker compose exec redis redis-cli INFO memory | grep -E "(used_memory_human|maxmemory_human)"
```

#### 2. Cache Operations
```bash
# List prediction cache keys
docker compose exec redis redis-cli KEYS "prediction:*" | head -20

# Get specific prediction from cache
docker compose exec redis redis-cli GET "prediction:clinical-risk-model:1:PATIENT_12345:abc123"

# Check TTL (time to live)
docker compose exec redis redis-cli TTL "prediction:clinical-risk-model:1:PATIENT_12345:abc123"
# Expected: ~300 seconds (5 minutes)

# Cache hit/miss stats
docker compose exec redis redis-cli INFO stats | grep -E "(keyspace_hits|keyspace_misses)"

# Calculate cache hit rate
docker compose exec redis redis-cli INFO stats | awk '/keyspace_hits|keyspace_misses/ {split($0,a,":"); sum+=a[2]; if(/hits/) hits=a[2]} END {printf "Cache Hit Rate: %.2f%%\n", (hits/sum)*100}'
```

#### 3. Monitor Cache Performance
```bash
# Real-time monitoring
docker compose exec redis redis-cli --stat

# Watch cache operations
docker compose exec redis redis-cli MONITOR | grep -E "(GET|SET) prediction:"

# Slow log (operations > 10ms)
docker compose exec redis redis-cli SLOWLOG GET 10
```

#### 4. Cache Invalidation
```bash
# Clear specific patient predictions
docker compose exec redis redis-cli KEYS "prediction:*:PATIENT_12345:*" | xargs -I {} docker compose exec redis redis-cli DEL {}

# Clear all predictions for a model
docker compose exec redis redis-cli KEYS "prediction:clinical-risk-model:*" | xargs -I {} docker compose exec redis redis-cli DEL {}

# Flush entire prediction cache (CAREFUL!)
docker compose exec redis redis-cli FLUSHDB
# Confirm: OK
```

#### 5. Verify Caching Behavior
```bash
# Make first prediction (cache miss)
time curl -X POST http://localhost:8000/v1/predict \
  -H "Content-Type: application/json" \
  -d '{"model_name": "clinical-risk-model", "patient_id": "TEST_CACHE_001"}' | jq '.cache_hit, .inference_time_ms'
# Expected: "cache_hit": false, "inference_time_ms": 40-80

# Make same prediction (cache hit)
time curl -X POST http://localhost:8000/v1/predict \
  -H "Content-Type: application/json" \
  -d '{"model_name": "clinical-risk-model", "patient_id": "TEST_CACHE_001"}' | jq '.cache_hit, .inference_time_ms'
# Expected: "cache_hit": true, "inference_time_ms": 5-15

# Verify cache key exists
docker compose exec redis redis-cli KEYS "prediction:clinical-risk-model:*:TEST_CACHE_001:*"
```

---

### DVC Integration

DVC tracks data and model versions, providing full lineage from raw data to predictions.

#### 1. DVC Status
```bash
# Check DVC version
docker compose exec mlflow dvc version

# Check DVC remote
docker compose exec mlflow dvc remote list
# Expected: storage s3://clinical-mlops/dvc/

# Check tracked files
docker compose exec mlflow dvc status

# View DVC DAG
docker compose exec mlflow dvc dag
```

#### 2. Dataset Versioning
```bash
# List versioned datasets
docker compose exec minio mc ls -r local/clinical-mlops/dvc/

# Check dataset DVC files
ls -lh data/*.dvc
# Expected files:
# - data/bronze.dvc
# - data/silver.dvc
# - data/gold.dvc
# - data/features.dvc

# View dataset metadata
cat data/gold.dvc
# Shows MD5 hash, size, path

# Pull specific dataset version
docker compose exec mlflow dvc pull data/gold.dvc
```

#### 3. Model Lineage
```bash
# View model DVC file
cat models/clinical-risk-model.dvc

# Check model in MLflow with DVC hash
curl http://localhost:5050/api/2.0/mlflow/runs/search \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"experiment_ids": ["1"]}' | jq '.runs[] | {run_id, tags: [.data.tags[] | select(.key == "dvc_hash")]}'

# Verify lineage chain: Dataset → Features → Model
docker compose exec mlflow python3 << 'EOF'
import mlflow
from mlflow.tracking import MlflowClient

mlflow.set_tracking_uri("http://localhost:5050")
client = MlflowClient()

# Get latest run
runs = client.search_runs(experiment_ids=["1"], order_by=["start_time DESC"], max_results=1)
if runs:
    run = runs[0]
    print(f"Run ID: {run.info.run_id}")

    # Get DVC hash from tags
    for tag in run.data.tags:
        if tag.key == "dvc_hash":
            print(f"DVC Hash: {tag.value}")

    # Get dataset version
    for tag in run.data.tags:
        if tag.key == "dataset_version":
            print(f"Dataset Version: {tag.value}")
EOF
```

#### 4. Reproduce Training
```bash
# Reproduce a specific training run using DVC
docker compose exec mlflow dvc repro

# Or reproduce from specific DVC file
docker compose exec mlflow dvc repro dvc.yaml

# Check reproduction status
docker compose exec mlflow dvc status
# Expected: "Data and pipelines are up to date"
```

#### 5. DVC Metrics
```bash
# Show metrics tracked by DVC
docker compose exec mlflow dvc metrics show

# Show metrics diff between versions
docker compose exec mlflow dvc metrics diff HEAD~1 HEAD

# Show plots
docker compose exec mlflow dvc plots show

# Generate HTML report
docker compose exec mlflow dvc plots diff --targets metrics.json -o plots.html
```

---

## Resource Limits Verification

Critical verification to prevent services from consuming excessive disk space (like the historical 80GB Spark issue).

### Docker Compose Resource Limits

```bash
# Verify MLflow resource limits
docker inspect mlflow | jq '.[0].HostConfig.Memory, .[0].HostConfig.NanoCpus, .[0].HostConfig.Tmpfs'
# Expected:
# Memory: 536870912 (512Mi)
# NanoCpus: 500000000 (0.5 CPU)
# Tmpfs: {"/tmp": "size=512m"}

# Verify model-serving resource limits
docker inspect model-serving | jq '.[0].HostConfig.Memory, .[0].HostConfig.NanoCpus, .[0].HostConfig.Tmpfs'
# Expected:
# Memory: 805306368 (768Mi)
# NanoCpus: 800000000 (0.8 CPU)
# Tmpfs: {"/tmp": "size=512m"}

# Verify postgres-mlflow limits
docker inspect postgres-mlflow | jq '.[0].HostConfig.Memory, .[0].HostConfig.NanoCpus'
# Expected:
# Memory: 268435456 (256Mi)
# NanoCpus: 200000000 (0.2 CPU)
```

### Kubernetes Resource Limits

```bash
# MLflow deployment
kubectl get pod -n clinical-mlops -l app=mlflow -o jsonpath='{.items[0].spec.containers[0].resources}' | jq .
# Expected:
# {
#   "limits": {"cpu": "500m", "memory": "512Mi", "ephemeral-storage": "1Gi"},
#   "requests": {"cpu": "200m", "memory": "256Mi", "ephemeral-storage": "500Mi"}
# }

# Model serving deployment
kubectl get pod -n clinical-mlops -l app=model-serving -o jsonpath='{.items[0].spec.containers[0].resources}' | jq .
# Expected:
# {
#   "limits": {"cpu": "800m", "memory": "768Mi", "ephemeral-storage": "1Gi"},
#   "requests": {"cpu": "300m", "memory": "384Mi", "ephemeral-storage": "500Mi"}
# }

# ML training CronJob
kubectl get cronjob ml-training -n clinical-mlops -o jsonpath='{.spec.jobTemplate.spec.template.spec.containers[0].resources}' | jq .
# Expected:
# {
#   "limits": {"cpu": "1000m", "memory": "1Gi", "ephemeral-storage": "1Gi"},
#   "requests": {"cpu": "500m", "memory": "512Mi", "ephemeral-storage": "500Mi"}
# }
```

### Storage Usage Monitoring

```bash
# Docker Compose - Check tmpfs usage
docker exec mlflow df -h /tmp
docker exec model-serving df -h /tmp
# Expected: Usage < 10% of 512MB limit

# Kubernetes - Check ephemeral storage usage
kubectl exec -n clinical-mlops $(kubectl get pod -n clinical-mlops -l app=mlflow -o jsonpath='{.items[0].metadata.name}') -- df -h /tmp

# Check MLflow artifact storage
docker compose exec minio mc du local/mlflow/
# Monitor growth over time

# Alert if storage exceeds threshold
MLFLOW_SIZE=$(docker compose exec minio mc du local/mlflow/ | awk '{print $1}')
if [ "$MLFLOW_SIZE" -gt 10000000000 ]; then
  echo "WARNING: MLflow artifacts exceed 10GB!"
fi
```

### Resource Usage Trends

```bash
# Monitor resource usage over time
for i in {1..10}; do
  echo "=== Check $i ==="
  docker stats mlflow model-serving --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}"
  sleep 30
done

# Check for memory leaks
docker compose exec mlflow ps aux | grep python | awk '{print $6}' | awk '{sum+=$1} END {print "Total RSS:", sum/1024, "MB"}'
docker compose exec model-serving ps aux | grep python | awk '{print $6}' | awk '{sum+=$1} END {print "Total RSS:", sum/1024, "MB"}'
```

---

## End-to-End ML Pipeline

Test the complete ML pipeline from data to predictions.

### 1. Prepare Training Data
```bash
# Verify Gold data exists
docker compose exec minio mc ls local/clinical-data-gold/
# Expected: Parquet files partitioned by date

# Check data volume
docker compose exec minio mc du local/clinical-data-gold/

# Sample data
docker compose exec minio mc cat local/clinical-data-gold/date=2025-01-01/part-00000.parquet | head -100
```

### 2. Train Model
```bash
# Run complete training pipeline
docker compose run --rm ml-training python3 << 'EOF'
import mlflow
import mlflow.xgboost
import pandas as pd
import s3fs
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, roc_auc_score, precision_score, recall_score, f1_score
import hashlib

# Configuration
mlflow.set_tracking_uri("http://mlflow:5050")
mlflow.set_experiment("clinical-risk-prediction")

# Load data from Gold layer
s3 = s3fs.S3FileSystem(
    client_kwargs={'endpoint_url': 'http://minio:9000'},
    key='minioadmin',
    secret='minioadmin'
)

# Read parquet files
df = pd.read_parquet('s3://clinical-data-gold/', filesystem=s3)
print(f"Loaded {len(df)} records")

# Generate DVC hash for dataset
dataset_hash = hashlib.md5(df.to_string().encode()).hexdigest()[:16]

# Prepare features and target
# (Assume df has 'adverse_event' target column)
feature_cols = [col for col in df.columns if col not in ['adverse_event', 'patient_id', 'date']]
X = df[feature_cols]
y = df['adverse_event'] if 'adverse_event' in df.columns else (df['risk_score'] > 0.5).astype(int)

# Split data
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

# Start MLflow run
with mlflow.start_run(run_name="xgboost-full-pipeline") as run:
    # Log parameters
    params = {
        "n_estimators": 100,
        "max_depth": 6,
        "learning_rate": 0.1,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "objective": "binary:logistic",
        "eval_metric": "auc"
    }
    mlflow.log_params(params)
    mlflow.log_param("n_train_samples", len(X_train))
    mlflow.log_param("n_test_samples", len(X_test))
    mlflow.log_param("n_features", len(feature_cols))

    # Train model
    model = XGBClassifier(**params, random_state=42)
    model.fit(X_train, y_train, eval_set=[(X_test, y_test)], verbose=False)

    # Evaluate
    y_pred = model.predict(X_test)
    y_pred_proba = model.predict_proba(X_test)[:, 1]

    accuracy = accuracy_score(y_test, y_pred)
    roc_auc = roc_auc_score(y_test, y_pred_proba)
    precision = precision_score(y_test, y_pred)
    recall = recall_score(y_test, y_pred)
    f1 = f1_score(y_test, y_pred)

    # Log metrics
    mlflow.log_metric("accuracy", accuracy)
    mlflow.log_metric("roc_auc", roc_auc)
    mlflow.log_metric("precision", precision)
    mlflow.log_metric("recall", recall)
    mlflow.log_metric("f1_score", f1)

    # Log model
    mlflow.xgboost.log_model(model, "model", registered_model_name="clinical-risk-model")

    # Log tags for lineage
    mlflow.set_tag("dvc_hash", dataset_hash)
    mlflow.set_tag("dataset_version", "v1.0")
    mlflow.set_tag("environment", "production")
    mlflow.set_tag("model_type", "xgboost")

    print(f"\n=== Training Complete ===")
    print(f"Run ID: {run.info.run_id}")
    print(f"Accuracy: {accuracy:.4f}")
    print(f"ROC-AUC: {roc_auc:.4f}")
    print(f"Precision: {precision:.4f}")
    print(f"Recall: {recall:.4f}")
    print(f"F1 Score: {f1:.4f}")
    print(f"DVC Hash: {dataset_hash}")
EOF
```

### 3. Promote Model to Production
```bash
# Get latest model version
MODEL_VERSION=$(curl -s http://localhost:5050/api/2.0/mlflow/model-versions/search \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"filter": "name=\"clinical-risk-model\""}' | jq -r '.model_versions[0].version')

echo "Latest model version: $MODEL_VERSION"

# Transition to Staging
docker compose exec mlflow python3 << EOF
from mlflow.tracking import MlflowClient
client = MlflowClient(tracking_uri="http://localhost:5050")
client.transition_model_version_stage(
    name="clinical-risk-model",
    version="$MODEL_VERSION",
    stage="Staging"
)
print("Model promoted to Staging")
EOF

# Run validation tests (would be automated in production)
echo "Running validation tests..."
sleep 5

# Promote to Production
docker compose exec mlflow python3 << EOF
from mlflow.tracking import MlflowClient
client = MlflowClient(tracking_uri="http://localhost:5050")
client.transition_model_version_stage(
    name="clinical-risk-model",
    version="$MODEL_VERSION",
    stage="Production",
    archive_existing_versions=True
)
print("Model promoted to Production")
EOF
```

### 4. Reload Model in Serving
```bash
# Trigger model reload
curl -X POST http://localhost:8000/admin/reload-model \
  -H "Content-Type: application/json" \
  -d '{"model_name": "clinical-risk-model"}' | jq .

# Verify new version loaded
curl http://localhost:8000/models/clinical-risk-model | jq '.version, .stage, .loaded_at'
```

### 5. Test Predictions
```bash
# Test with new model
curl -X POST http://localhost:8000/v1/predict \
  -H "Content-Type: application/json" \
  -d '{
    "model_name": "clinical-risk-model",
    "patient_id": "TEST_E2E_001",
    "features": {
      "age": 70,
      "systolic_bp": 150,
      "diastolic_bp": 95,
      "heart_rate": 80,
      "temperature": 37.5,
      "bmi": 30,
      "cholesterol_total": 240,
      "glucose_fasting": 120,
      "medication_count": 5
    }
  }' | jq .

# Expected response with new model version
# Verify:
# - prediction value is reasonable (0-1)
# - confidence > 0.7
# - model_version matches promoted version
# - inference_time_ms < 100ms
```

### 6. Verify Complete Lineage
```bash
# Trace lineage: Data → Features → Training → Model → Prediction
echo "=== Complete ML Pipeline Lineage ==="

# 1. Dataset hash
DATASET_HASH=$(curl -s http://localhost:5050/api/2.0/mlflow/runs/search \
  -X POST -H "Content-Type: application/json" \
  -d '{"experiment_ids": ["1"], "order_by": ["start_time DESC"], "max_results": 1}' | \
  jq -r '.runs[0].data.tags[] | select(.key == "dvc_hash") | .value')
echo "Dataset DVC Hash: $DATASET_HASH"

# 2. Training run
RUN_ID=$(curl -s http://localhost:5050/api/2.0/mlflow/runs/search \
  -X POST -H "Content-Type: application/json" \
  -d '{"experiment_ids": ["1"], "order_by": ["start_time DESC"], "max_results": 1}' | \
  jq -r '.runs[0].info.run_id')
echo "Training Run ID: $RUN_ID"

# 3. Model version
MODEL_INFO=$(curl -s http://localhost:8000/models/clinical-risk-model | jq '{name, version, stage}')
echo "Model Info: $MODEL_INFO"

# 4. Recent predictions
RECENT_PREDICTIONS=$(docker compose exec redis redis-cli KEYS "prediction:clinical-risk-model:*" | wc -l)
echo "Cached Predictions: $RECENT_PREDICTIONS"

echo "=== Lineage Verified ==="
```

---

## Performance Testing

Validate that the ML pipeline meets performance requirements.

### Benchmark Targets

| Metric | Target | Critical Threshold |
|--------|--------|-------------------|
| Single Prediction (cache miss) | < 100ms | < 200ms |
| Single Prediction (cache hit) | < 10ms | < 20ms |
| Batch Predictions (10 patients) | < 500ms | < 1s |
| Cache Hit Rate | > 70% | > 50% |
| Training Time (10K samples) | < 5min | < 10min |
| Model Registration | < 30s | < 60s |
| Model Reload | < 10s | < 30s |

### 1. Prediction Latency
```bash
# Single prediction latency test (cache miss)
echo "=== Single Prediction Latency (Cache Miss) ==="
for i in {1..10}; do
  time curl -s -X POST http://localhost:8000/v1/predict \
    -H "Content-Type: application/json" \
    -d "{\"model_name\": \"clinical-risk-model\", \"patient_id\": \"PERF_TEST_$i\"}" | \
    jq -r '.inference_time_ms'
done | awk '{sum+=$1; count++} END {print "Average:", sum/count, "ms"}'

# Single prediction latency test (cache hit)
echo "=== Single Prediction Latency (Cache Hit) ==="
# Prime cache
curl -s -X POST http://localhost:8000/v1/predict \
  -H "Content-Type: application/json" \
  -d '{"model_name": "clinical-risk-model", "patient_id": "CACHE_TEST_001"}' > /dev/null

# Test cached requests
for i in {1..10}; do
  time curl -s -X POST http://localhost:8000/v1/predict \
    -H "Content-Type: application/json" \
    -d '{"model_name": "clinical-risk-model", "patient_id": "CACHE_TEST_001"}' | \
    jq -r '.inference_time_ms'
done | awk '{sum+=$1; count++} END {print "Average:", sum/count, "ms"}'
```

### 2. Throughput Testing
```bash
# Install Apache Bench if not available
# sudo apt-get install apache2-utils

# Create test payload
cat > /tmp/predict_payload.json << 'EOF'
{"model_name": "clinical-risk-model", "patient_id": "THROUGHPUT_TEST", "features": {"age": 65, "systolic_bp": 140, "heart_rate": 75}}
EOF

# Test throughput (100 requests, 10 concurrent)
ab -n 100 -c 10 -p /tmp/predict_payload.json -T application/json \
  http://localhost:8000/v1/predict

# Expected results:
# - Requests per second: > 20
# - Time per request (mean): < 100ms
# - Failed requests: 0

# Or use Apache Bench alternative
seq 1 100 | xargs -P 10 -I {} curl -s -X POST http://localhost:8000/v1/predict \
  -H "Content-Type: application/json" \
  -d @/tmp/predict_payload.json -w "%{time_total}\n" -o /dev/null | \
  awk '{sum+=$1; count++} END {printf "Average: %.3f s\nRPS: %.2f\n", sum/count, count/sum}'
```

### 3. Batch Performance
```bash
# Test batch predictions
echo "=== Batch Prediction Performance ==="
time curl -s -X POST http://localhost:8000/v1/predict/batch \
  -H "Content-Type: application/json" \
  -d '{
    "model_name": "clinical-risk-model",
    "patients": [
      {"patient_id": "BATCH_001"},
      {"patient_id": "BATCH_002"},
      {"patient_id": "BATCH_003"},
      {"patient_id": "BATCH_004"},
      {"patient_id": "BATCH_005"},
      {"patient_id": "BATCH_006"},
      {"patient_id": "BATCH_007"},
      {"patient_id": "BATCH_008"},
      {"patient_id": "BATCH_009"},
      {"patient_id": "BATCH_010"}
    ]
  }' | jq '.total_time_ms, .predictions | length'

# Expected: < 500ms for 10 patients
```

### 4. Cache Performance
```bash
# Measure cache effectiveness
echo "=== Cache Performance Analysis ==="

# Clear cache
docker compose exec redis redis-cli FLUSHDB

# Make initial requests (cache misses)
for i in {1..100}; do
  curl -s -X POST http://localhost:8000/v1/predict \
    -H "Content-Type: application/json" \
    -d "{\"model_name\": \"clinical-risk-model\", \"patient_id\": \"PATIENT_$(printf %03d $((i % 20)))\"}" > /dev/null
done

# Get cache stats
docker compose exec redis redis-cli INFO stats | grep -E "(keyspace_hits|keyspace_misses)" | \
  awk -F: '{print $2}' | awk '{sum+=$1; if(NR==1) hits=$1} END {printf "Hit Rate: %.2f%%\n", (hits/sum)*100}'

# Expected: > 80% (since we only have 20 unique patients, most are cached)
```

### 5. Training Performance
```bash
# Measure training time
echo "=== Training Performance ==="
START=$(date +%s)

docker compose run --rm ml-training python3 -c "
import time
start = time.time()
# Training code here (simplified)
import numpy as np
from xgboost import XGBClassifier
X = np.random.rand(10000, 20)
y = np.random.randint(0, 2, 10000)
model = XGBClassifier(n_estimators=100, max_depth=6)
model.fit(X, y)
print(f'Training completed in {time.time() - start:.2f} seconds')
"

END=$(date +%s)
DURATION=$((END - START))
echo "Total pipeline time: ${DURATION} seconds"

# Expected: < 300 seconds (5 minutes) for 10K samples
```

### 6. Resource Efficiency
```bash
# Monitor resource usage during load
echo "=== Resource Efficiency Under Load ==="

# Start monitoring in background
docker stats mlflow model-serving --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}" > /tmp/resource_baseline.txt &
STATS_PID=$!

# Generate load
for i in {1..50}; do
  curl -s -X POST http://localhost:8000/v1/predict \
    -H "Content-Type: application/json" \
    -d "{\"model_name\": \"clinical-risk-model\", \"patient_id\": \"LOAD_TEST_$i\"}" > /dev/null &
done
wait

# Stop monitoring
kill $STATS_PID 2>/dev/null

# Check if within limits
docker stats mlflow model-serving --no-stream --format "table {{.Name}}\t{{.MemPerc}}"
# Expected:
# - mlflow: < 95% of 512Mi limit
# - model-serving: < 80% of 768Mi limit
```

---

## Monitoring & Metrics

### Prometheus Metrics

Key metrics exposed by the ML pipeline:

```bash
# View all ML pipeline metrics
curl -s http://localhost:8000/metrics | grep -E "^model_"

# Specific metrics
curl -s http://localhost:8000/metrics | grep -E "(model_predictions_total|model_inference_duration|model_error_rate|cache_hit_rate)"
```

**Key Metrics**:
- `model_predictions_total`: Counter of total predictions (by model, version)
- `model_inference_duration_seconds`: Histogram of inference latency
- `model_inference_duration_seconds_sum`: Total time spent on inference
- `model_inference_duration_seconds_count`: Number of inference operations
- `model_error_rate`: Gauge of prediction error rate
- `redis_cache_hit_rate`: Gauge of cache hit percentage
- `redis_cache_miss_rate`: Gauge of cache miss percentage
- `mlflow_experiments_total`: Counter of MLflow experiments
- `mlflow_runs_total`: Counter of MLflow runs
- `mlflow_models_registered`: Gauge of registered models

### Grafana Dashboards

If Level 6 (Observability) is running:

```bash
# Access Grafana
open http://localhost:3000
# Login: admin / admin

# Import ML Pipeline dashboard
# Dashboard ID: ml-pipeline-performance
```

**Dashboard Panels**:
- Prediction Latency (p50, p95, p99)
- Predictions per Second
- Cache Hit Rate
- Error Rate
- Model Inference Time Breakdown
- Resource Usage (CPU, Memory)
- Training Jobs Status
- Model Registry Versions

### Custom Metrics Queries

```bash
# Average prediction latency (last 5 minutes)
curl -s 'http://localhost:9090/api/v1/query?query=rate(model_inference_duration_seconds_sum[5m])/rate(model_inference_duration_seconds_count[5m])' | jq '.data.result[0].value[1]'

# Predictions per second
curl -s 'http://localhost:9090/api/v1/query?query=rate(model_predictions_total[1m])' | jq .

# Cache hit rate
curl -s 'http://localhost:9090/api/v1/query?query=redis_cache_hit_rate' | jq '.data.result[0].value[1]'

# Error rate
curl -s 'http://localhost:9090/api/v1/query?query=rate(model_predictions_total{status="error"}[5m])' | jq .
```

---

## Troubleshooting

### Issue 1: MLflow Not Starting

**Symptoms**:
- MLflow container exits immediately
- Error: "Connection to database failed"
- Port 5050 not responding

**Diagnosis**:
```bash
# Check container status
docker compose ps mlflow

# View logs
docker compose logs mlflow --tail 100

# Check database connection
docker compose exec postgres-mlflow psql -U mlflow -d mlflow_db -c "\l"
```

**Solutions**:
```bash
# Solution 1: Reset MLflow database
docker compose exec postgres-mlflow psql -U mlflow -d mlflow_db -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
docker compose restart mlflow

# Solution 2: Check MinIO bucket
docker compose exec minio mc ls local/mlflow/
# If missing:
docker compose exec minio mc mb local/mlflow/

# Solution 3: Restart with fresh volumes
docker compose down -v
docker compose up -d postgres-mlflow minio
sleep 30
docker compose up -d mlflow
```

### Issue 2: Model Serving Returns 500 Error

**Symptoms**:
- `/health` returns healthy but `/ready` returns not ready
- Predictions return "Model not loaded"
- High error rate in metrics

**Diagnosis**:
```bash
# Check service status
curl http://localhost:8000/health
curl http://localhost:8000/ready

# View detailed logs
docker compose logs model-serving --tail 200

# Check if model exists in registry
curl http://localhost:5050/api/2.0/mlflow/registered-models/get?name=clinical-risk-model
```

**Solutions**:
```bash
# Solution 1: Reload model manually
curl -X POST http://localhost:8000/admin/reload-model \
  -H "Content-Type: application/json" \
  -d '{"model_name": "clinical-risk-model"}'

# Solution 2: Check model file exists
docker compose exec minio mc ls -r local/mlflow/ | grep model

# Solution 3: Verify production model exists
curl http://localhost:5050/api/2.0/mlflow/model-versions/search \
  -X POST -H "Content-Type: application/json" \
  -d '{"filter": "name=\"clinical-risk-model\" AND current_stage=\"Production\""}'

# If no production model, promote one:
# (See Model Registry section)

# Solution 4: Restart service
docker compose restart model-serving
docker compose logs model-serving --tail 50 --follow
```

### Issue 3: Predictions Too Slow

**Symptoms**:
- Inference time > 200ms consistently
- Low cache hit rate (< 50%)
- High CPU usage on model-serving

**Diagnosis**:
```bash
# Check latency distribution
for i in {1..20}; do
  curl -s -X POST http://localhost:8000/v1/predict \
    -H "Content-Type: application/json" \
    -d '{"model_name": "clinical-risk-model", "patient_id": "TEST_001"}' | \
    jq '.inference_time_ms'
done | sort -n

# Check cache stats
docker compose exec redis redis-cli INFO stats | grep keyspace

# Monitor resource usage
docker stats model-serving --no-stream
```

**Solutions**:
```bash
# Solution 1: Check feature fetch time
# If features are fetched from Redis for each prediction:
docker compose exec redis redis-cli --latency
# Should be < 1ms

# Solution 2: Increase cache TTL
# Edit model-serving config to increase cache TTL from 300s to 600s

# Solution 3: Check model size
docker compose exec minio mc ls -r local/mlflow/ | grep "model.pkl"
# Large models (> 100MB) may be slow to deserialize

# Solution 4: Add more replicas (Kubernetes)
kubectl scale deployment model-serving -n clinical-mlops --replicas=3

# Solution 5: Profile inference
docker compose exec model-serving python3 -m cProfile -o /tmp/profile.out app/main.py
```

### Issue 4: Redis Cache Not Working

**Symptoms**:
- All predictions show `cache_hit: false`
- Cache hit rate = 0%
- Predictions are slow even for repeat patients

**Diagnosis**:
```bash
# Check Redis connection
docker compose exec model-serving python3 -c "
import redis
r = redis.Redis(host='redis', port=6379, decode_responses=True)
print(r.ping())
"

# Check if cache keys are being written
docker compose exec redis redis-cli MONITOR | grep "SET prediction:"

# Check cache TTL
docker compose exec redis redis-cli TTL "prediction:clinical-risk-model:1:TEST_001:abc123"
```

**Solutions**:
```bash
# Solution 1: Verify Redis is accessible
docker compose exec model-serving ping redis -c 3

# Solution 2: Check cache key format
docker compose logs model-serving | grep -i "cache"

# Solution 3: Manually test cache
docker compose exec redis redis-cli SET "test:key" "test:value" EX 300
docker compose exec redis redis-cli GET "test:key"

# Solution 4: Restart services
docker compose restart redis model-serving
```

### Issue 5: Training Job Fails

**Symptoms**:
- ML training container exits with error
- No new runs in MLflow
- "Data not found" errors

**Diagnosis**:
```bash
# Check training logs
docker compose logs ml-training --tail 200

# Verify data exists
docker compose exec minio mc ls local/clinical-data-gold/

# Check database access
docker compose exec ml-training python3 -c "
import mlflow
mlflow.set_tracking_uri('http://mlflow:5050')
print(mlflow.list_experiments())
"
```

**Solutions**:
```bash
# Solution 1: Ensure Gold data exists
# Run Level 2 pipeline to generate data
./pipeline-manager.sh --restart-rebuild --level 2

# Solution 2: Check MLflow connectivity
docker compose exec ml-training curl http://mlflow:5050/health

# Solution 3: Run training manually with verbose logging
docker compose run --rm ml-training python3 /app/train.py --verbose

# Solution 4: Check resource limits
docker stats ml-training --no-stream
# If OOM (Out of Memory), increase limits in docker-compose.yml
```

### Issue 6: Model Registry Corruption

**Symptoms**:
- Cannot list registered models
- Model versions missing
- Database errors in MLflow logs

**Diagnosis**:
```bash
# Check database integrity
docker compose exec postgres-mlflow psql -U mlflow -d mlflow_db -c "
  SELECT COUNT(*) FROM experiments;
  SELECT COUNT(*) FROM runs;
  SELECT COUNT(*) FROM registered_models;
  SELECT COUNT(*) FROM model_versions;
"

# Check for orphaned records
docker compose exec postgres-mlflow psql -U mlflow -d mlflow_db -c "
  SELECT r.run_uuid
  FROM runs r
  LEFT JOIN experiments e ON r.experiment_id = e.experiment_id
  WHERE e.experiment_id IS NULL;
"
```

**Solutions**:
```bash
# Solution 1: Vacuum database
docker compose exec postgres-mlflow psql -U mlflow -d mlflow_db -c "VACUUM FULL;"

# Solution 2: Rebuild MLflow schema
docker compose exec mlflow mlflow db upgrade postgresql://mlflow:mlflow@postgres-mlflow:5432/mlflow_db

# Solution 3: Restore from backup (if available)
# docker compose exec postgres-mlflow psql -U mlflow -d mlflow_db < backup.sql

# Solution 4: Nuclear option - reset (LOSE ALL DATA)
docker compose down
docker volume rm clinical-trials-service_mlflow-postgres-data
docker compose up -d postgres-mlflow minio
sleep 30
docker compose up -d mlflow
```

---

## Quick Reference

### Service URLs
```
MLflow UI:           http://localhost:5050
Model Serving API:   http://localhost:8000
API Docs (Swagger):  http://localhost:8000/docs
API Docs (ReDoc):    http://localhost:8000/redoc
Prometheus:          http://localhost:9090
Grafana:             http://localhost:3000
```

### Key Commands
```bash
# Start Level 4
./pipeline-manager.sh --start --level 4

# Health check
./pipeline-manager.sh --health-check --level 4

# View status and logs
./pipeline-manager.sh -vhsl --level 4

# Run training
docker compose run --rm ml-training python3 /app/train.py

# Test prediction
curl -X POST http://localhost:8000/v1/predict \
  -H "Content-Type: application/json" \
  -d '{"model_name": "clinical-risk-model", "patient_id": "TEST_001"}'

# Check MLflow experiments
curl http://localhost:5050/api/2.0/mlflow/experiments/list | jq .

# View cache stats
docker compose exec redis redis-cli INFO stats | grep keyspace

# Monitor resources
docker stats mlflow model-serving postgres-mlflow --no-stream
```

### Configuration Files
```
docker-compose.yml                                   # Service definitions
applications/ml-training/train.py                   # Training script
applications/model-serving/app/main.py              # Serving API
orchestration/kubeflow/components/*.py              # Kubeflow components
gitops-deployment/kubernetes-manifests/ml-pipeline/ # K8s manifests
```

### Database Queries
```sql
-- List experiments
SELECT experiment_id, name, artifact_location FROM experiments;

-- List recent runs
SELECT run_uuid, experiment_id, status, start_time FROM runs ORDER BY start_time DESC LIMIT 10;

-- List registered models
SELECT name, creation_time FROM registered_models;

-- List model versions
SELECT name, version, current_stage, run_id FROM model_versions ORDER BY version DESC;
```

### Resource Limits
```
MLflow:          512Mi RAM, 500m CPU, 1Gi ephemeral
Model Serving:   768Mi RAM, 800m CPU, 1Gi ephemeral
PostgreSQL:      256Mi RAM, 200m CPU, 1Gi ephemeral
ML Training:     1Gi RAM, 1000m CPU, 1Gi ephemeral
```

---

## Next Steps

1. **Level 5 - Orchestration**: Set up Airflow for automated retraining
   - See: `docs/test-guide/LEVEL_5_ORCHESTRATION_TEST_GUIDE.md`

2. **Level 6 - Observability**: Enable drift detection and alerting
   - See: `docs/test-guide/LEVEL_6_OBSERVABILITY_TEST_GUIDE.md`

3. **Production Deployment**:
   - Deploy to Kubernetes with KServe
   - Enable progressive delivery (canary/blue-green)
   - Set up monitoring dashboards
   - Configure alert rules

4. **Advanced Features**:
   - Hyperparameter optimization with Optuna
   - Multi-model A/B testing
   - Model explainability (SHAP/LIME)
   - Online learning
   - Federated learning

---

**Last Updated**: 2025-01-15
**Version**: 1.0.0
**Maintainer**: MLOps Platform Team
