# Storage Architecture: Hybrid PVC and MinIO S3

> Design notes, not part of the canonical Kustomize route. Latency, cost and capacity figures are general guidance, not measurements from this repository. The manifests these notes describe are under `examples/manifests/`.

## Overview

The Clinical MLOps platform splits persistence across two storage tiers:

- **Block storage (Kubernetes PVCs)**: Used by databases, caches, and message brokers that require low latency, high IOPS, and transactional filesystem semantics.
- **Object storage (MinIO S3)**: Used for large artifacts, parquet datasets, task logs, and backups.

This separation keeps fixed-size PVCs small while allowing S3-compatible tools and services to target either MinIO locally or managed object storage (AWS S3, Azure Blob, GCS) by changing endpoint configuration.

## Storage Tiers

### Block Storage (PVCs)

Used for stateful services requiring low latency (<1ms), high IOPS, and ACID or sequential disk writes.

| Service | Storage Type | Size | Purpose |
|---------|--------------|------|---------|
| PostgreSQL (MLflow) | PVC | 10Gi | Experiment metadata, model registry |
| PostgreSQL (Airflow) | PVC | 10Gi | DAG state, task instances |
| Redis | PVC | 5Gi | Online features, prediction cache |
| Kafka | PVC | 20Gi | Message queue, event streaming |
| Zookeeper | PVC | 5Gi | Kafka coordination |

Total PVC allocation: 50Gi.

### Object Storage (MinIO S3)

Used for large files (>1MB), write-once/read-many data, shared pod access, and bucket versioning.

| Data Type | MinIO Bucket | Purpose | Lifecycle / Retention |
|-----------|--------------|---------|-----------------------|
| MLflow Artifacts | `mlflow-artifacts` | Model files, plots, metrics | Indefinite |
| Model Artifacts | `model-artifacts` | Model versions | 90 days |
| Airflow Logs | `airflow-logs` | Task execution logs | 30 days |
| Feature Store | `feature-store` | Offline features (parquet) | 30 days |
| Training Data | `training-data` | Historical datasets | 90 days |
| Backups | `backups` | PostgreSQL dumps, volume snapshots | 30 days |
| Kubernetes Volumes | `kubernetes-volumes` | CSI-provisioned volumes | Varies |

Bucket creation and lifecycle rules are automated by `scripts/setup-minio-storage.sh`.

## Implementation Details

### MinIO Service Endpoints

MinIO runs in Kubernetes as an S3-compatible object store:

```text
API:         minio.clinical-mlops.svc.cluster.local:9000
Console:     minio.clinical-mlops.svc.cluster.local:9001
Credentials: minio-credentials Kubernetes Secret
```

Verify buckets with the MinIO client (`mc`):

```bash
mc ls myminio/
```

### Service Integrations

#### 1. MLflow (S3 Artifact Storage)

Manifest: `kubernetes-manifests/ml-pipeline/mlflow-s3.yaml`

```yaml
env:
- name: MLFLOW_S3_ENDPOINT_URL
  value: "http://minio:9000"
- name: MLFLOW_DEFAULT_ARTIFACT_ROOT
  value: "s3://mlflow-artifacts/"
- name: AWS_ACCESS_KEY_ID
  valueFrom:
    secretKeyRef:
      name: minio-credentials
      key: accessKey
```

Data flow:

```text
Experiment logged -> PostgreSQL (run metadata)
                  -> MinIO s3://mlflow-artifacts/ (models, plots, files)
```

#### 2. Airflow (S3 Remote Logging)

Manifest: `kubernetes-manifests/orchestration/airflow-s3-logs.yaml`

```yaml
env:
- name: AIRFLOW__LOGGING__REMOTE_LOGGING
  value: "True"
- name: AIRFLOW__LOGGING__REMOTE_BASE_LOG_FOLDER
  value: "s3://airflow-logs"
```

Data flow:

```text
Task execution -> local log write -> upload to s3://airflow-logs/ -> local cleanup
```

#### 3. Feature Store (S3 Offline Store)

Manifest: `kubernetes-manifests/feature-engineering/feature-store-s3.yaml`

```yaml
env:
- name: FEATURE_STORE_TYPE
  value: "s3"
- name: FEATURE_STORE_S3_BUCKET
  value: "feature-store"
- name: OFFLINE_STORE_PATH
  value: "s3://feature-store/offline/"
```

Data flow:

```text
Feature engineering job -> Parquet files in s3://feature-store/offline/
                        -> Online features cached in Redis
```

#### 4. Model Serving (S3 Model Download)

Manifest: `kubernetes-manifests/ml-pipeline/model-serving-s3.yaml`

```yaml
initContainers:
- name: download-model
  image: minio/mc:latest
  command:
  - mc mirror minio/model-artifacts/production/latest /models/
```

Data flow:

```text
Training -> s3://model-artifacts/production/<version>
Pod start -> initContainer copies model to /models/ (emptyDir) -> main container loads model
```

## Optional S3 CSI StorageClass

`kubernetes-manifests/infrastructure/minio-storage-class.yaml` defines a `StorageClass` (`minio-s3`) using the `ru.yandex.s3.csi` provisioner and `geesefs` mounter backed by the `kubernetes-volumes` bucket:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: minio-s3
provisioner: ru.yandex.s3.csi
parameters:
  bucket: kubernetes-volumes
  mounter: geesefs
```

Use CSI mounts only when a workload requires a POSIX filesystem interface. Direct S3 API access is simpler and has lower overhead for MLflow, Airflow, feature stores, and model downloads.

## Illustrative Cloud Cost Comparison (500GB)

Using typical cloud unit rates ($0.10/GB-month for block storage, $0.023/GB-month for standard object storage):

- **All block PVCs (500GB)**: `500 x $0.10 = $50.00/month`
- **Hybrid (50GB PVC + 450GB S3)**: `(50 x $0.10) + (450 x $0.023) = $5.00 + $10.35 = $15.35/month`

## Migration from Docker Compose Volumes

In Docker Compose, artifacts and logs use named volumes (`mlflow-artifacts`, `airflow-logs`, `feature-data`, `model-cache`). In the Kubernetes S3 manifests, those mounts are replaced by environment variables pointing to MinIO (`http://minio:9000`) and the target bucket paths (`s3://mlflow-artifacts`, `s3://airflow-logs`, `s3://feature-store`, `s3://model-artifacts`).

## Backup and Restore

Backup schedules and CronJobs are defined in `kubernetes-manifests/production/backup-restore.yaml` and `kubernetes-manifests/storage/backup-cronjob.yaml`.

### PVC Snapshots with Velero

```bash
velero schedule create daily-pvc \
  --schedule="0 2 * * *" \
  --include-namespaces=clinical-mlops \
  --snapshot-volumes

# Restore from a named backup
velero restore create --from-backup daily-pvc-20250128
```

### S3 Bucket Mirroring with MinIO Client

```bash
# Back up to offsite S3
mc mirror minio/mlflow-artifacts s3://backup-bucket/mlflow-artifacts/
mc mirror minio/model-artifacts s3://backup-bucket/model-artifacts/

# Restore from offsite S3
mc mirror s3://backup-bucket/mlflow-artifacts/ minio/mlflow-artifacts/
```

## Tuning Guidelines

- **MLflow**: Use multipart uploads for files larger than 5MB and cache downloaded artifacts locally when reusing models.
- **Airflow**: Compress task logs and apply bucket lifecycle rules for log expiration.
- **Feature Store**: Partition parquet files by date, use snappy compression, and keep hot lookup features in Redis.

## Monitoring

MinIO exposes Prometheus metrics at `/minio/v2/metrics/cluster` (scraped by `minio-metrics` in `kubernetes-manifests/observability/service-monitors.yaml`):

- `minio_s3_requests_total`
- `minio_s3_traffic_sent_bytes`
- `minio_bucket_usage_total_bytes`

## Security

- Configure bucket access policies per bucket (`scripts/setup-minio-storage.sh` keeps `airflow-logs`, `feature-store`, `training-data`, `backups`, and `kubernetes-volumes` private and enables versioning on `mlflow-artifacts`, `model-artifacts`, and `backups`).
- Store MinIO keys in Kubernetes Secrets (`minio-credentials`), not plaintext manifests.
- Enable TLS for S3 API traffic and server-side encryption (AES-256) when deploying outside local Kind clusters.

## Usage Guidelines

Use PVCs for databases, caches, and message queues. Use S3 for files larger than 1MB, model artifacts, datasets, logs, and backups. Avoid storing high volumes of tiny files (<100KB) or high-frequency random writes in S3, and avoid mounting S3 as a POSIX filesystem unless required.

## Quick Reference

### MinIO Client Commands

```bash
mc ls myminio/
mc cp model.pkl myminio/model-artifacts/
mc mirror ./models/ myminio/model-artifacts/
mc anonymous set download myminio/mlflow-artifacts
```

### Common Environment Variables

```yaml
AWS_ENDPOINT_URL: http://minio:9000
S3_ENDPOINT: http://minio:9000
AWS_ACCESS_KEY_ID: <from secret>
AWS_SECRET_ACCESS_KEY: <from secret>
AWS_DEFAULT_REGION: us-east-1
```

## Cloud Migration to AWS S3

1. Replace `AWS_ENDPOINT_URL` (`http://minio:9000`) with the AWS S3 endpoint (or omit it to use the SDK default).
2. Switch static credentials to IAM roles for service accounts (IRSA) using a `ServiceAccount` annotation (`eks.amazonaws.com/role-arn`).
3. Sync existing objects with `mc mirror minio/mlflow-artifacts/ s3://<target-bucket>/`.

## LocalStack Integration

MinIO handles S3 object storage while LocalStack emulates other AWS services for local development (SQS, SNS, DynamoDB, Secrets Manager, CloudWatch Logs, Kinesis, EventBridge, SSM).

See [LocalStack Integration Guide](../../localstack/LOCALSTACK_INTEGRATION.md).
