# Storage Architecture Comparison

> Design notes, not part of the canonical Kustomize route. Latency, cost and capacity figures are general guidance, not measurements from this repository. The manifests these notes describe are under `examples/manifests/`.

## Architecture Overview

```text
+-------------------------------------------------------------------+
|                     CLINICAL MLOPS PLATFORM                       |
|                     Hybrid Storage Layout                         |
+-------------------------------------------------------------------+

+--------------------------+        +-------------------------------+
| BLOCK STORAGE (PVCs)     |        | OBJECT STORAGE (MinIO S3)     |
+--------------------------+        +-------------------------------+
| PostgreSQL               |        | MLflow Artifacts              |
|  - MLflow metadata: 10Gi |        |  - s3://mlflow-artifacts      |
|  - Airflow state:   10Gi |        |                               |
|  - Latency: <1ms         |        | Model Artifacts               |
|                          |        |  - s3://model-artifacts       |
| Redis                    |        |                               |
|  - Online features:  5Gi |        | Feature Store (Parquet)       |
|  - Latency: <1ms         |        |  - s3://feature-store         |
|                          |        |                               |
| Kafka + Zookeeper        |        | Airflow Logs                  |
|  - Kafka:           20Gi |        |  - s3://airflow-logs          |
|  - Zookeeper:        5Gi |        |                               |
|  - Sequential writes     |        | Training Data & Backups       |
|                          |        |  - s3://training-data         |
| Total: 50Gi fixed PVCs   |        |  - s3://backups               |
| High IOPS, low latency   |        |  - Versioning, 10-50ms HTTP   |
+--------------------------+        +-------------------------------+
```

## Storage Decision Matrix

| Characteristic | Block Storage (PVC) | Object Storage (S3 / MinIO) |
|----------------|---------------------|-----------------------------|
| Access Pattern | Random read/write | Sequential read, write-once |
| Typical Object Size | < 1MB | > 1MB |
| Latency Target | < 1ms | 10-100ms acceptable |
| IOPS Profile | High (database / queue workloads) | Moderate (HTTP throughput bound) |
| Data Type | Structured databases, WALs, caches | Unstructured files, parquet, logs |
| Built-in Versioning | No | Yes |
| Retention | Short-term / active state | Long-term / archival |
| Multi-Pod Sharing | Typically single pod (RWO) | Concurrent access from many pods |
| Unit Cost (cloud) | Higher per GB | Lower per GB |

## Data Flow Examples

### 1. MLflow Experiment Logging

```text
Client logs experiment
  |
  +---> PostgreSQL (PVC): run ID, parameters, metrics, tags (~10KB)
  |
  +---> MinIO S3 (s3://mlflow-artifacts): model.pkl, plots, logs (MBs-GBs)
```

### 2. Model Serving Startup

```text
Model Serving pod starts
  |
  v
Init container (minio/mc) --downloads--> s3://model-artifacts/production/<version>/model.pkl
  | writes to /models/ (emptyDir)
  v
Main container loads /models/ into memory and serves /predict
  |
  v
Redis (PVC) caches prediction responses
```

### 3. Feature Store Read and Write Paths

```text
Feature Engineering job runs
  |
  +---> MinIO S3 (offline store): s3://feature-store/offline/<date>/features.parquet
  |       Used for training and batch scoring
  |
  +---> Redis (online store): HSET features:patient_123 {...} (24h TTL)
          Used for low-latency online inference
```

## Illustrative Cost Comparison (1TB Total Storage)

Using typical cloud unit rates ($0.10/GB-month for block storage, $0.023/GB-month for standard object storage) for a 1TB dataset:

### All Block Storage (PVCs)

```text
1,000 GB PVC x $0.10/GB = $100.00/month ($1,200.00/year)
```

Requires volume resizing and snapshot management as artifacts grow.

### Hybrid Layout

```text
Block Storage (PVCs):
  PostgreSQL (MLflow):   10 GB x $0.10  = $1.00
  PostgreSQL (Airflow):  10 GB x $0.10  = $1.00
  Redis:                  5 GB x $0.10  = $0.50
  Kafka:                 20 GB x $0.10  = $2.00
  Zookeeper:              5 GB x $0.10  = $0.50
  Subtotal (50 GB):                       $5.00/month

Object Storage (S3 / MinIO):
  MLflow artifacts:     400 GB x $0.023 = $9.20
  Model artifacts:      200 GB x $0.023 = $4.60
  Feature store:        200 GB x $0.023 = $4.60
  Airflow logs:          75 GB x $0.023 = $1.73
  Backups:               75 GB x $0.023 = $1.73
  Subtotal (950 GB):                     $21.85/month

Total: $26.85/month ($322.20/year)
```

## Performance Characteristics

### Database Workloads (PostgreSQL)

| Dimension | PVC | S3 Object Store |
|-----------|-----|-----------------|
| Query and row insert latency | Sub-millisecond to low millisecond | Tens to hundreds of milliseconds |
| Random read/write IOPS | High | Low (object-level HTTP operations) |
| Transactions | ACID | Not applicable (object API) |

Databases belong on block storage (PVCs) or a managed database service.

### Artifact Workloads (Models, Logs, Parquet)

| Dimension | PVC | S3 Object Store |
|-----------|-----|-----------------|
| Multi-pod concurrent reads | Requires RWX storage class | Native HTTP access |
| Object versioning | External tooling required | Built-in bucket versioning |
| Capacity scaling | Manual PVC resize | Scales with object store capacity |
| Lifecycle expiration | CronJob or manual cleanup | Native bucket lifecycle policies |

Large files, logs, and versioned artifacts belong on object storage.

## Evolution Path

### Stage 1: Docker Compose Volumes

All state uses Docker volumes (`postgres_data`, `redis_data`, `kafka_data`, `mlflow_artifacts`, `airflow_logs`, `feature_data`, `model_cache`).

### Stage 2: Kubernetes Hybrid (Current Manifests)

- PVCs: `postgres-mlflow-pvc` (10Gi), `postgres-airflow-pvc` (10Gi), `redis-pvc` (5Gi), `kafka-pvc` (20Gi), `zookeeper-pvc` (5Gi).
- MinIO S3 buckets: `mlflow-artifacts`, `model-artifacts`, `airflow-logs`, `feature-store`, `training-data`, `backups`.

### Stage 3: Managed Cloud Services

- Managed stateful services: RDS PostgreSQL, ElastiCache Redis, Managed Kafka (MSK).
- Managed object storage: AWS S3 (or equivalent) with the same bucket layout.

## Monitoring and Alerts

### PVC Alerts (Prometheus)

```yaml
- name: PVCAlmostFull
  expr: kubelet_volume_stats_used_bytes / kubelet_volume_stats_capacity_bytes > 0.85
  severity: warning

- name: PVCFull
  expr: kubelet_volume_stats_used_bytes / kubelet_volume_stats_capacity_bytes > 0.95
  severity: critical
```

### S3 Alerts (MinIO Metrics)

```yaml
- name: BucketSizeGrowing
  expr: rate(minio_bucket_usage_total_bytes[1h]) > 1e9
  severity: info

- name: HighS3ErrorRate
  expr: rate(minio_s3_requests_errors_total[5m]) > 0.01
  severity: warning
```

## Usage Summary

- **Use PVCs** for PostgreSQL, Redis, Kafka, Zookeeper, and local scratch workspaces that need low latency or POSIX semantics.
- **Use MinIO / S3** for MLflow artifacts, serialized models, Airflow logs, offline parquet feature tables, training datasets, and backups.
