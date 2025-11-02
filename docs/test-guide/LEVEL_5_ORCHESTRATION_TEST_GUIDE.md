# Level 5: Orchestration Testing Guide

## Table of Contents
- [Overview](#overview)
- [Current Status](#current-status)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Component Testing](#component-testing)
  - [Airflow Webserver](#airflow-webserver)
  - [Airflow Scheduler](#airflow-scheduler)
  - [Airflow Workers](#airflow-workers)
  - [PostgreSQL Database](#postgresql-database)
  - [DAG Management](#dag-management)
- [Operational DAGs](#operational-dags)
  - [Daily Batch Processing](#daily-batch-processing)
  - [Feature Sync](#feature-sync)
  - [Feature Engineering](#feature-engineering)
  - [Data Quality](#data-quality)
  - [Model Performance](#model-performance)
- [Automated Retraining](#automated-retraining)
- [Kubeflow Integration](#kubeflow-integration)
- [Resource Limits Verification](#resource-limits-verification)
- [Monitoring & Logging](#monitoring--logging)
- [Troubleshooting](#troubleshooting)
- [Quick Reference](#quick-reference)

---

## Overview

**Level 5: Orchestration** provides the workflow automation and scheduling infrastructure for the Clinical Trials MLOps platform. This level orchestrates data pipelines, ML training, model deployment, and monitoring.

**Key Components**:
- **Airflow**: Workflow orchestration platform
- **5 Operational DAGs**: Automated data and ML pipelines
- **Kubeflow Integration**: ML training orchestration
- **Alert-Driven Retraining**: Automated model updates based on drift
- **PostgreSQL**: Airflow metadata database

**Architecture**:
```
Airflow Scheduler → DAGs → Task Execution (Workers)
      ↓                ↓              ↓
  Metadata DB    Kubeflow Trigger    External Services
      ↓                ↓              (Spark, MLflow, Features)
  Task History    Training Pipeline
      ↓                ↓
  Monitoring      Model Registry
```

**5 Operational DAGs**:
1. **daily_batch_processing**: Bronze → Silver → Gold (2 AM daily)
2. **feature_sync**: Offline → Online features (every 15 minutes)
3. **feature_engineering**: Generate features (hourly)
4. **data_quality_checks**: Validate data (every 4 hours)
5. **model_performance_monitoring**: Track model metrics (every 2 hours)

**Retraining Workflow**:
- Alert Detection (EvidentlyAI/Prometheus)
- Validation & DVC Snapshot
- Trigger Kubeflow Training
- Evaluate & Register (MLflow)
- A/B Testing
- Auto-Promotion
- Deploy (ArgoCD)

---

## Current Status

### Service Status

| Service | Container Name | Status | Port(s) | Resource Limits |
|---------|---------------|--------|---------|-----------------|
| Airflow Webserver | airflow-webserver | Running | 8085 | 768Mi RAM, 800m CPU, 1Gi ephemeral |
| Airflow Scheduler | airflow-scheduler | Running | - | 768Mi RAM, 800m CPU, 1Gi ephemeral |
| Airflow Worker | airflow-worker | Running | 8793 | 1Gi RAM, 1000m CPU, 1Gi ephemeral |
| PostgreSQL (Airflow) | postgres-airflow | Running | 5434 | 512Mi RAM, 500m CPU, 1Gi ephemeral |
| Flower (Celery UI) | airflow-flower | Running | 5555 | 256Mi RAM, 300m CPU, 512Mi ephemeral |

### DAG Status

Check DAG status:
```bash
# View all DAGs
docker compose exec airflow-webserver airflow dags list

# Check active DAGs
docker compose exec airflow-webserver airflow dags list-runs -d daily_batch_processing --state success

# View DAG details
docker compose exec airflow-webserver airflow dags show daily_batch_processing
```

Expected DAGs:
- `daily_batch_processing`: Active, scheduled at 2 AM
- `feature_sync`: Active, every 15 minutes
- `feature_engineering`: Active, hourly
- `data_quality_checks`: Active, every 4 hours
- `model_performance_monitoring`: Active, every 2 hours

### Resource Monitoring

```bash
# Check resource usage
docker stats airflow-webserver airflow-scheduler airflow-worker postgres-airflow --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}"

# Expected usage:
# airflow-webserver: ~600Mi/768Mi (78%)
# airflow-scheduler: ~500Mi/768Mi (65%)
# airflow-worker: ~700Mi/1Gi (70%)
# postgres-airflow: ~120Mi/512Mi (23%)
```

---

## Prerequisites

Before testing Level 5, ensure:

1. **Level 0-4 Running**: Infrastructure, ingestion, processing, features, ML pipeline operational
2. **Services Healthy**: All downstream services (Spark, MLflow, Redis, MinIO) healthy
3. **DAGs Present**: DAG files exist in `orchestration/airflow/dags/`
4. **Database Initialized**: Airflow metadata database ready
5. **Network**: Port 8085, 5555 available

Verify prerequisites:
```bash
# Check previous levels
./pipeline-manager.sh --health-check --level 4

# Verify DAG files exist
ls -lh orchestration/airflow/dags/
# Expected: *.py files for 5 DAGs

# Check database
docker compose exec postgres-airflow psql -U airflow -d airflow -c "\dt" | grep dag

# Check ports
netstat -tuln | grep -E ':(8085|5555)'
```

---

## Quick Start

### Start Orchestration (Level 5)
```bash
# Start Level 5 services (includes Level 0-4 dependencies)
./pipeline-manager.sh --start --level 5

# Wait for initialization (60-90 seconds)
# Airflow needs time to initialize database and load DAGs
sleep 90

# Verify services are up
./pipeline-manager.sh --health-check --level 5

# Check service status
docker compose ps airflow-webserver airflow-scheduler airflow-worker postgres-airflow
```

### Access Airflow UI
```bash
# Open Airflow Web UI
open http://localhost:8085

# Login credentials
# Username: admin
# Password: admin

# Or via CLI
curl http://localhost:8085/health

# Check API
curl -u admin:admin http://localhost:8085/api/v1/health
```

### Quick DAG Trigger
```bash
# Trigger a test DAG manually
docker compose exec airflow-webserver airflow dags trigger feature_sync

# Check DAG run status
docker compose exec airflow-webserver airflow dags list-runs -d feature_sync --no-backfill

# View logs
docker compose exec airflow-webserver airflow tasks logs feature_sync sync_features 2025-01-15
```

---

## Component Testing

### Airflow Webserver

The webserver provides the web UI and REST API for Airflow.

#### 1. Health Checks
```bash
# Basic health check
curl http://localhost:8085/health
# Expected: {"metadatabase": {"status": "healthy"}, "scheduler": {"status": "healthy"}}

# API health
curl -u admin:admin http://localhost:8085/api/v1/health | jq .

# Check version
curl http://localhost:8085/api/v1/version | jq .
# Expected: {"version": "2.8.x", ...}

# Service info
docker compose exec airflow-webserver airflow version
```

#### 2. Web UI Access
```bash
# Open UI in browser
open http://localhost:8085

# Login: admin / admin

# Navigate to:
# - DAGs page: View all workflows
# - Runs page: Recent DAG executions
# - Tasks page: Individual task instances
# - Admin > Variables: Configuration variables
# - Admin > Connections: External system connections
```

**UI Features to Test**:
- **DAGs**: View, trigger, pause/unpause DAGs
- **Graph View**: Visualize DAG structure
- **Tree View**: See historical runs
- **Gantt Chart**: Task timing analysis
- **Task Logs**: View execution logs
- **Code**: View DAG source code

#### 3. REST API
```bash
# List all DAGs
curl -u admin:admin http://localhost:8085/api/v1/dags | jq '.dags[] | {dag_id, is_active, is_paused}'

# Get specific DAG
curl -u admin:admin http://localhost:8085/api/v1/dags/daily_batch_processing | jq .

# List DAG runs
curl -u admin:admin http://localhost:8085/api/v1/dags/feature_sync/dagRuns | jq '.dag_runs[] | {dag_run_id, state, start_date}'

# Trigger DAG via API
curl -X POST http://localhost:8085/api/v1/dags/feature_sync/dagRuns \
  -u admin:admin \
  -H "Content-Type: application/json" \
  -d '{
    "conf": {
      "date": "2025-01-15",
      "force": true
    }
  }' | jq .

# Get task instance
curl -u admin:admin \
  "http://localhost:8085/api/v1/dags/feature_sync/dagRuns/manual__2025-01-15/taskInstances/sync_features" | jq .
```

#### 4. Monitoring
```bash
# Check webserver logs
docker compose logs airflow-webserver --tail 100 --follow

# Monitor access logs
docker compose exec airflow-webserver tail -f /opt/airflow/logs/airflow-webserver.log

# Resource usage
docker stats airflow-webserver --no-stream
```

---

### Airflow Scheduler

The scheduler monitors DAGs and triggers task execution.

#### 1. Scheduler Health
```bash
# Check scheduler status
docker compose exec airflow-scheduler airflow jobs check --job-type SchedulerJob
# Expected: "SchedulerJob is running"

# View scheduler logs
docker compose logs airflow-scheduler --tail 100

# Check for errors
docker compose logs airflow-scheduler | grep -i error

# Monitor scheduling activity
docker compose exec airflow-scheduler tail -f /opt/airflow/logs/scheduler/latest/*.log
```

#### 2. Scheduler Metrics
```bash
# Database queries for scheduler stats
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    COUNT(*) FILTER (WHERE state = 'running') as running,
    COUNT(*) FILTER (WHERE state = 'success') as success,
    COUNT(*) FILTER (WHERE state = 'failed') as failed,
    COUNT(*) FILTER (WHERE state = 'queued') as queued
  FROM task_instance
  WHERE execution_date > NOW() - INTERVAL '1 day';
"

# Check recent scheduler heartbeats
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    hostname,
    latest_heartbeat,
    NOW() - latest_heartbeat as time_since_heartbeat
  FROM job
  WHERE job_type = 'SchedulerJob'
    AND state = 'running'
  ORDER BY latest_heartbeat DESC;
"

# Expected: time_since_heartbeat < 30 seconds
```

#### 3. DAG Parsing
```bash
# Check DAG parsing
docker compose exec airflow-scheduler airflow dags list
# Should show all 5 DAGs

# Check for DAG import errors
docker compose exec airflow-scheduler airflow dags list-import-errors

# Parse specific DAG
docker compose exec airflow-scheduler airflow dags show daily_batch_processing

# Reparse DAGs
docker compose exec airflow-scheduler airflow dags reserialize
```

#### 4. Scheduler Configuration
```bash
# View scheduler configuration
docker compose exec airflow-scheduler airflow config get-value scheduler scheduler_heartbeat_sec
# Expected: 5

# Check parallelism
docker compose exec airflow-scheduler airflow config get-value core parallelism
docker compose exec airflow-scheduler airflow config get-value core max_active_runs_per_dag

# View all config
docker compose exec airflow-scheduler airflow config list | grep scheduler
```

---

### Airflow Workers

Workers execute tasks from the queue (Celery executor).

#### 1. Worker Health
```bash
# Check worker status
docker compose ps airflow-worker

# View worker logs
docker compose logs airflow-worker --tail 100 --follow

# Check Celery worker status
docker compose exec airflow-worker celery -A airflow.executors.celery_executor.app inspect active

# Check worker stats
docker compose exec airflow-worker celery -A airflow.executors.celery_executor.app inspect stats
```

#### 2. Task Execution
```bash
# Check active tasks
docker compose exec airflow-worker celery -A airflow.executors.celery_executor.app inspect active

# Check reserved tasks (queued)
docker compose exec airflow-worker celery -A airflow.executors.celery_executor.app inspect reserved

# Check registered tasks
docker compose exec airflow-worker celery -A airflow.executors.celery_executor.app inspect registered | grep airflow
```

#### 3. Flower UI (Celery Monitoring)
```bash
# Open Flower UI
open http://localhost:5555

# Check Flower API
curl http://localhost:5555/api/workers | jq .

# Get worker stats
curl http://localhost:5555/api/workers | jq '.[] | {hostname, status, active, processed}'

# Check task history
curl http://localhost:5555/api/tasks | jq 'to_entries | .[0:5]'
```

#### 4. Worker Logs
```bash
# View task execution logs
docker compose exec airflow-worker ls -lh /opt/airflow/logs/dag_id=*/run_id=*/task_id=*/

# View specific task log
docker compose exec airflow-worker cat /opt/airflow/logs/dag_id=feature_sync/run_id=manual__*/task_id=sync_features/attempt=1.log

# Monitor for errors
docker compose logs airflow-worker | grep -i -E "(error|exception|failed)"
```

---

### PostgreSQL Database

PostgreSQL stores Airflow metadata, DAG runs, task instances, and logs.

#### 1. Database Health
```bash
# Check database status
docker compose exec postgres-airflow psql -U airflow -d airflow -c "SELECT version();"

# Check database size
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    pg_size_pretty(pg_database_size('airflow')) as db_size;
"

# Check connection count
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    count(*) as connections,
    state
  FROM pg_stat_activity
  GROUP BY state;
"
```

#### 2. Schema Verification
```bash
# List all tables
docker compose exec postgres-airflow psql -U airflow -d airflow -c "\dt"

# Key tables to verify:
# - dag, dag_run, task_instance, task_fail
# - job, log, variable, connection
# - xcom, import_error, rendered_task_instance_fields

# Check table sizes
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    schemaname,
    tablename,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
  FROM pg_tables
  WHERE schemaname = 'public'
  ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
  LIMIT 10;
"
```

#### 3. Query DAG Metadata
```bash
# List all DAGs in database
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    dag_id,
    is_active,
    is_paused,
    last_parsed_time,
    last_expired
  FROM dag
  ORDER BY last_parsed_time DESC;
"

# Count DAG runs by state
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    state,
    COUNT(*) as count
  FROM dag_run
  WHERE execution_date > NOW() - INTERVAL '7 days'
  GROUP BY state;
"

# Recent DAG runs
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    dag_id,
    run_id,
    state,
    execution_date,
    start_date,
    end_date,
    (end_date - start_date) as duration
  FROM dag_run
  ORDER BY execution_date DESC
  LIMIT 10;
"
```

#### 4. Task Instance Queries
```bash
# Task success rate
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    dag_id,
    task_id,
    COUNT(*) FILTER (WHERE state = 'success') as success,
    COUNT(*) FILTER (WHERE state = 'failed') as failed,
    ROUND(100.0 * COUNT(*) FILTER (WHERE state = 'success') / COUNT(*), 2) as success_rate
  FROM task_instance
  WHERE execution_date > NOW() - INTERVAL '7 days'
  GROUP BY dag_id, task_id
  ORDER BY failed DESC;
"

# Average task duration
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    dag_id,
    task_id,
    AVG(EXTRACT(EPOCH FROM (end_date - start_date))) as avg_duration_seconds,
    MAX(EXTRACT(EPOCH FROM (end_date - start_date))) as max_duration_seconds
  FROM task_instance
  WHERE state = 'success'
    AND execution_date > NOW() - INTERVAL '7 days'
  GROUP BY dag_id, task_id
  ORDER BY avg_duration_seconds DESC
  LIMIT 10;
"

# Failed tasks
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    dag_id,
    task_id,
    execution_date,
    start_date,
    end_date,
    try_number
  FROM task_instance
  WHERE state = 'failed'
  ORDER BY start_date DESC
  LIMIT 10;
"
```

#### 5. Database Maintenance
```bash
# Vacuum database
docker compose exec postgres-airflow psql -U airflow -d airflow -c "VACUUM ANALYZE;"

# Check bloat
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    tablename,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
  FROM pg_tables
  WHERE schemaname = 'public'
  ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
  LIMIT 5;
"

# Clear old task instances (older than 30 days)
docker compose exec airflow-scheduler airflow db clean --clean-before-timestamp "2024-12-15" --yes
```

---

### DAG Management

Manage and monitor DAG lifecycles.

#### 1. List and Inspect DAGs
```bash
# List all DAGs
docker compose exec airflow-webserver airflow dags list

# Show DAG structure
docker compose exec airflow-webserver airflow dags show daily_batch_processing

# Show DAG details
docker compose exec airflow-webserver airflow dags details daily_batch_processing

# Check DAG dependencies
docker compose exec airflow-webserver airflow dags list-dag-runs --dag-id feature_sync
```

#### 2. Pause/Unpause DAGs
```bash
# Pause a DAG (stop scheduling)
docker compose exec airflow-webserver airflow dags pause feature_sync

# Unpause a DAG
docker compose exec airflow-webserver airflow dags unpause feature_sync

# Check pause state
curl -u admin:admin http://localhost:8085/api/v1/dags/feature_sync | jq '.is_paused'
```

#### 3. Trigger DAGs
```bash
# Trigger DAG manually
docker compose exec airflow-webserver airflow dags trigger daily_batch_processing

# Trigger with configuration
docker compose exec airflow-webserver airflow dags trigger feature_sync \
  --conf '{"date": "2025-01-15", "force": true}'

# Trigger via API
curl -X POST http://localhost:8085/api/v1/dags/feature_engineering/dagRuns \
  -u admin:admin \
  -H "Content-Type: application/json" \
  -d '{
    "logical_date": "2025-01-15T12:00:00Z",
    "conf": {"model_type": "xgboost"}
  }'

# Check triggered run
docker compose exec airflow-webserver airflow dags list-runs -d feature_sync --no-backfill | head -5
```

#### 4. Task Management
```bash
# List tasks in a DAG
docker compose exec airflow-webserver airflow tasks list daily_batch_processing

# Test a task (dry run)
docker compose exec airflow-webserver airflow tasks test feature_sync sync_features 2025-01-15

# Get task state
docker compose exec airflow-webserver airflow tasks state feature_sync sync_features 2025-01-15

# Clear task state (re-run)
docker compose exec airflow-webserver airflow tasks clear feature_sync \
  --start-date 2025-01-15 \
  --end-date 2025-01-15 \
  --yes
```

#### 5. Backfill
```bash
# Backfill DAG runs for date range
docker compose exec airflow-webserver airflow dags backfill \
  --start-date 2025-01-01 \
  --end-date 2025-01-07 \
  feature_engineering

# Check backfill progress
docker compose exec airflow-webserver airflow dags list-runs -d feature_engineering --state running

# Cancel backfill (if needed)
# Find the backfill job and kill it
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT id, state FROM job WHERE job_type = 'BackfillJob' ORDER BY start_date DESC LIMIT 5;
"
```

---

## Operational DAGs

### Daily Batch Processing

Processes data from Bronze → Silver → Gold layers daily at 2 AM.

#### DAG Configuration
```python
# orchestration/airflow/dags/daily_batch_processing.py
schedule_interval="0 2 * * *"  # 2 AM daily
catchup=False
max_active_runs=1
```

#### 1. Trigger Manually
```bash
# Trigger for today
docker compose exec airflow-webserver airflow dags trigger daily_batch_processing

# Trigger for specific date
docker compose exec airflow-webserver airflow dags trigger daily_batch_processing \
  --conf '{"execution_date": "2025-01-15"}'

# Monitor progress
watch -n 5 'docker compose exec airflow-webserver airflow dags state daily_batch_processing 2025-01-15'
```

#### 2. Check Task Progress
```bash
# View task states
docker compose exec airflow-webserver airflow tasks states-for-dag-run daily_batch_processing manual__2025-01-15

# View specific task log
docker compose exec airflow-webserver airflow tasks logs daily_batch_processing process_bronze_to_silver 2025-01-15

# Check task duration
curl -u admin:admin \
  "http://localhost:8085/api/v1/dags/daily_batch_processing/dagRuns/manual__2025-01-15/taskInstances" | \
  jq '.task_instances[] | {task_id, state, duration}'
```

#### 3. Verify Output
```bash
# Check Silver layer data (output of Bronze → Silver task)
docker compose exec minio mc ls local/clinical-data-silver/date=2025-01-15/

# Check Gold layer data (output of Silver → Gold task)
docker compose exec minio mc ls local/clinical-data-gold/date=2025-01-15/

# Verify data quality
docker compose exec minio mc du local/clinical-data-silver/date=2025-01-15/
docker compose exec minio mc du local/clinical-data-gold/date=2025-01-15/
```

#### 4. Monitor Performance
```bash
# Get execution time
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    task_id,
    start_date,
    end_date,
    EXTRACT(EPOCH FROM (end_date - start_date)) as duration_seconds
  FROM task_instance
  WHERE dag_id = 'daily_batch_processing'
    AND execution_date::date = '2025-01-15'
  ORDER BY start_date;
"

# Expected durations:
# - process_bronze_to_silver: < 300s (5 min)
# - process_silver_to_gold: < 1800s (30 min)
```

---

### Feature Sync

Syncs features from offline store (MinIO) to online store (Redis) every 15 minutes.

#### DAG Configuration
```python
# orchestration/airflow/dags/feature_sync.py
schedule_interval="*/15 * * * *"  # Every 15 minutes
catchup=False
max_active_runs=1
```

#### 1. Trigger and Monitor
```bash
# Trigger manually
docker compose exec airflow-webserver airflow dags trigger feature_sync

# Check recent runs
docker compose exec airflow-webserver airflow dags list-runs -d feature_sync --no-backfill | head -10

# View current run status
docker compose exec airflow-webserver airflow dags state feature_sync $(date +%Y-%m-%d)
```

#### 2. Verify Sync
```bash
# Check offline feature count (MinIO)
docker compose exec minio mc ls -r local/clinical-data-features/ | wc -l

# Check online feature count (Redis)
docker compose exec redis redis-cli DBSIZE

# Compare specific patient features
PATIENT_ID="PATIENT_12345"
DATE=$(date +%Y-%m-%d)

# Offline (MinIO - via feature service)
docker compose exec feature-engineering python3 << EOF
import pandas as pd
import s3fs
s3 = s3fs.S3FileSystem(client_kwargs={'endpoint_url': 'http://minio:9000'}, key='minioadmin', secret='minioadmin')
df = pd.read_parquet(f's3://clinical-data-features/date=$DATE/', filesystem=s3)
patient_features = df[df['patient_id'] == '$PATIENT_ID']
print(patient_features.to_dict('records'))
EOF

# Online (Redis)
docker compose exec redis redis-cli HGETALL "feature:$PATIENT_ID:$DATE"
```

#### 3. Sync Metrics
```bash
# Get sync stats from logs
docker compose logs airflow-worker | grep -i "feature_sync" | grep -i "synced"

# Check task duration
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    execution_date,
    start_date,
    end_date,
    EXTRACT(EPOCH FROM (end_date - start_date)) as duration_seconds,
    state
  FROM task_instance
  WHERE dag_id = 'feature_sync'
    AND task_id = 'sync_features'
  ORDER BY execution_date DESC
  LIMIT 10;
"

# Expected: < 120 seconds (2 minutes)
```

---

### Feature Engineering

Generates features from Gold layer data every hour.

#### DAG Configuration
```python
# orchestration/airflow/dags/feature_engineering.py
schedule_interval="0 * * * *"  # Hourly
catchup=False
max_active_runs=1
```

#### 1. Trigger and Monitor
```bash
# Trigger manually
docker compose exec airflow-webserver airflow dags trigger feature_engineering

# Monitor progress
docker compose exec airflow-webserver airflow dags list-runs -d feature_engineering | head -5

# View task logs
docker compose exec airflow-webserver airflow tasks logs feature_engineering generate_features $(date +%Y-%m-%d)
```

#### 2. Verify Feature Generation
```bash
# Check feature output
docker compose exec minio mc ls local/clinical-data-features/date=$(date +%Y-%m-%d)/

# Count generated features
docker compose exec minio mc cat local/clinical-data-features/date=$(date +%Y-%m-%d)/part-00000.parquet | wc -l

# Verify DVC tracking
docker compose exec feature-engineering dvc status data/features.dvc
```

#### 3. Feature Validation
```bash
# Check feature schema
docker compose exec feature-engineering python3 << 'EOF'
import pandas as pd
import s3fs
s3 = s3fs.S3FileSystem(client_kwargs={'endpoint_url': 'http://minio:9000'}, key='minioadmin', secret='minioadmin')
df = pd.read_parquet('s3://clinical-data-features/', filesystem=s3)
print(f"Columns: {len(df.columns)}")
print(f"Rows: {len(df)}")
print(f"Features: {[col for col in df.columns if col not in ['patient_id', 'date']][:10]}")
EOF

# Expected: 120+ features
```

---

### Data Quality Checks

Validates data quality (freshness, schema, anomalies) every 4 hours.

#### DAG Configuration
```python
# orchestration/airflow/dags/data_quality_checks.py
schedule_interval="0 */4 * * *"  # Every 4 hours
catchup=False
max_active_runs=1
```

#### 1. Trigger Quality Checks
```bash
# Trigger manually
docker compose exec airflow-webserver airflow dags trigger data_quality_checks

# Check results
docker compose exec airflow-webserver airflow tasks logs data_quality_checks check_bronze_freshness $(date +%Y-%m-%d)
docker compose exec airflow-webserver airflow tasks logs data_quality_checks check_silver_schema $(date +%Y-%m-%d)
docker compose exec airflow-webserver airflow tasks logs data_quality_checks check_gold_anomalies $(date +%Y-%m-%d)
```

#### 2. View Quality Metrics
```bash
# Check XCom results (task outputs)
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    task_id,
    key,
    value
  FROM xcom
  WHERE dag_id = 'data_quality_checks'
    AND execution_date::date = CURRENT_DATE
  ORDER BY task_id;
"

# Expected XCom keys:
# - freshness_status
# - schema_validation_status
# - anomaly_detection_results
```

#### 3. Quality Alerts
```bash
# Check for failed quality checks
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    task_id,
    execution_date,
    state,
    try_number
  FROM task_instance
  WHERE dag_id = 'data_quality_checks'
    AND state = 'failed'
  ORDER BY execution_date DESC
  LIMIT 10;
"

# View failure logs
docker compose logs airflow-worker | grep -i -A10 "data_quality_checks.*failed"
```

---

### Model Performance Monitoring

Tracks model performance metrics every 2 hours.

#### DAG Configuration
```python
# orchestration/airflow/dags/model_performance_monitoring.py
schedule_interval="0 */2 * * *"  # Every 2 hours
catchup=False
max_active_runs=1
```

#### 1. Trigger Monitoring
```bash
# Trigger manually
docker compose exec airflow-webserver airflow dags trigger model_performance_monitoring

# View monitoring tasks
docker compose exec airflow-webserver airflow tasks list model_performance_monitoring

# Expected tasks:
# - collect_prediction_metrics
# - calculate_model_accuracy
# - check_drift_scores
# - update_mlflow_metrics
```

#### 2. Check Model Metrics
```bash
# View task outputs
docker compose exec airflow-webserver airflow tasks logs model_performance_monitoring collect_prediction_metrics $(date +%Y-%m-%d)

# Check metrics in MLflow
curl http://localhost:5050/api/v1/metrics/clinical-risk-model | jq .

# Check Prometheus metrics
curl http://localhost:9090/api/v1/query?query=model_predictions_total | jq .
```

#### 3. Drift Detection Results
```bash
# View drift check results
docker compose exec airflow-webserver airflow tasks logs model_performance_monitoring check_drift_scores $(date +%Y-%m-%d)

# Check XCom for drift scores
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    task_id,
    key,
    value
  FROM xcom
  WHERE dag_id = 'model_performance_monitoring'
    AND key LIKE '%drift%'
  ORDER BY timestamp DESC
  LIMIT 5;
"

# If drift detected, check for retraining trigger
docker compose exec airflow-webserver airflow dags list-runs -d retraining_dag | head -5
```

---

## Automated Retraining

Alert-driven retraining workflow triggered by drift or degradation.

### Retraining Workflow

```
Alert (Drift/Degradation)
    ↓
Validate Alert (check thresholds)
    ↓
Create DVC Snapshot (data lineage)
    ↓
Trigger Kubeflow Training Pipeline
    ↓
Wait for Training Completion
    ↓
Evaluate Model (MLflow)
    ↓
A/B Test (shadow deployment)
    ↓
Validate Performance (vs production)
    ↓
Promote to Production (if better)
    ↓
Deploy via ArgoCD
    ↓
Monitor & Alert
```

### 1. Simulate Alert
```bash
# Simulate drift alert (manually)
curl -X POST http://localhost:8085/api/v1/dags/retraining_dag/dagRuns \
  -u admin:admin \
  -H "Content-Type: application/json" \
  -d '{
    "conf": {
      "alert_type": "data_drift",
      "drift_score": 0.35,
      "model_name": "clinical-risk-model",
      "trigger_source": "evidentlyai"
    }
  }'

# Check retraining DAG triggered
docker compose exec airflow-webserver airflow dags list-runs -d retraining_dag --no-backfill
```

### 2. Monitor Retraining
```bash
# Monitor retraining progress
watch -n 10 'docker compose exec airflow-webserver airflow tasks states-for-dag-run retraining_dag manual__$(date +%Y-%m-%d)'

# View task logs
docker compose exec airflow-webserver airflow tasks logs retraining_dag validate_alert $(date +%Y-%m-%d)
docker compose exec airflow-webserver airflow tasks logs retraining_dag create_dvc_snapshot $(date +%Y-%m-%d)
docker compose exec airflow-webserver airflow tasks logs retraining_dag trigger_kubeflow_training $(date +%Y-%m-%d)
```

### 3. Verify DVC Snapshot
```bash
# Check DVC snapshot created
docker compose exec mlflow dvc status

# View snapshot metadata
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    key,
    value
  FROM xcom
  WHERE dag_id = 'retraining_dag'
    AND key = 'dvc_snapshot_hash';
"
```

### 4. Check Training Status
```bash
# Check if Kubeflow training triggered
# (Requires Kubeflow running)
kubectl get pipelineruns -n kubeflow --sort-by=.metadata.creationTimestamp

# Or check MLflow for new runs
curl http://localhost:5050/api/v1/mlflow/runs/search \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"experiment_ids": ["1"], "order_by": ["start_time DESC"], "max_results": 1}' | \
  jq '.runs[0] | {run_id, status, start_time, tags}'
```

### 5. A/B Testing
```bash
# Check A/B test results
docker compose exec airflow-webserver airflow tasks logs retraining_dag ab_test_evaluation $(date +%Y-%m-%d)

# View XCom results
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    key,
    value
  FROM xcom
  WHERE dag_id = 'retraining_dag'
    AND key IN ('ab_test_results', 'promotion_decision');
"
```

### 6. Deployment
```bash
# Check if model promoted
curl http://localhost:5050/api/v1/mlflow/model-versions/search \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"filter": "name=\"clinical-risk-model\" AND current_stage=\"Production\""}' | \
  jq '.model_versions[0] | {version, run_id, current_stage, last_updated_timestamp}'

# Check ArgoCD sync (if using GitOps)
kubectl get applications -n argocd model-serving -o jsonpath='{.status.sync.status}'
# Expected: Synced
```

---

## Kubeflow Integration

Airflow triggers Kubeflow Pipelines for ML training.

### 1. Kubeflow Connection Setup
```bash
# Check Airflow connection to Kubeflow
docker compose exec airflow-webserver airflow connections get kubeflow_default

# If not exists, create connection
docker compose exec airflow-webserver airflow connections add kubeflow_default \
  --conn-type http \
  --conn-host "http://ml-pipeline.kubeflow.svc.cluster.local:8888" \
  --conn-extra '{"namespace": "kubeflow"}'
```

### 2. Trigger Kubeflow Pipeline
```bash
# Trigger training pipeline via Airflow
docker compose exec airflow-webserver airflow dags trigger kubeflow_training_pipeline \
  --conf '{
    "pipeline_name": "clinical-risk-training",
    "model_type": "xgboost",
    "n_estimators": 100,
    "max_depth": 6
  }'

# Monitor Airflow task that triggers Kubeflow
docker compose exec airflow-webserver airflow tasks logs kubeflow_training_pipeline trigger_pipeline $(date +%Y-%m-%d)
```

### 3. Monitor Kubeflow Run
```bash
# Check Kubeflow pipeline runs (requires kubectl)
kubectl get pipelineruns -n kubeflow

# Get latest run details
kubectl describe pipelinerun -n kubeflow $(kubectl get pipelineruns -n kubeflow --sort-by=.metadata.creationTimestamp -o jsonpath='{.items[-1].metadata.name}')

# View run logs
kubectl logs -n kubeflow -l pipeline/runid=<run-id>
```

### 4. Airflow Sensor for Kubeflow
```bash
# Check if Airflow is waiting for Kubeflow completion
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    task_id,
    state,
    start_date,
    NOW() - start_date as waiting_time
  FROM task_instance
  WHERE dag_id = 'kubeflow_training_pipeline'
    AND task_id = 'wait_for_pipeline_completion'
    AND state = 'running';
"
```

---

## Resource Limits Verification

Verify orchestration services stay within resource limits.

### Docker Compose Limits

```bash
# Airflow Webserver
docker inspect airflow-webserver | jq '.[0].HostConfig.Memory, .[0].HostConfig.NanoCpus, .[0].HostConfig.Tmpfs'
# Expected:
# Memory: 805306368 (768Mi)
# NanoCpus: 800000000 (0.8 CPU)
# Tmpfs: {"/tmp": "size=512m"}

# Airflow Scheduler
docker inspect airflow-scheduler | jq '.[0].HostConfig.Memory, .[0].HostConfig.NanoCpus, .[0].HostConfig.Tmpfs'
# Expected:
# Memory: 805306368 (768Mi)
# NanoCpus: 800000000 (0.8 CPU)
# Tmpfs: {"/tmp": "size=512m"}

# Airflow Worker
docker inspect airflow-worker | jq '.[0].HostConfig.Memory, .[0].HostConfig.NanoCpus'
# Expected:
# Memory: 1073741824 (1Gi)
# NanoCpus: 1000000000 (1.0 CPU)
```

### Kubernetes Limits

```bash
# Airflow webserver
kubectl get pod -n clinical-mlops -l app=airflow-webserver -o jsonpath='{.items[0].spec.containers[0].resources}' | jq .
# Expected:
# {
#   "limits": {"cpu": "800m", "memory": "768Mi", "ephemeral-storage": "1Gi"},
#   "requests": {"cpu": "200m", "memory": "256Mi", "ephemeral-storage": "500Mi"}
# }

# Airflow scheduler
kubectl get pod -n clinical-mlops -l app=airflow-scheduler -o jsonpath='{.items[0].spec.containers[0].resources}' | jq .

# Airflow worker
kubectl get pod -n clinical-mlops -l app=airflow-worker -o jsonpath='{.items[0].spec.containers[0].resources}' | jq .
```

### Storage Monitoring

```bash
# Check tmpfs usage
docker exec airflow-webserver df -h /tmp
docker exec airflow-scheduler df -h /tmp
docker exec airflow-worker df -h /tmp
# Expected: Usage < 20% of 512MB limit

# Monitor database size over time
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    pg_size_pretty(pg_database_size('airflow')) as current_size;
"

# Alert if > 5GB
DB_SIZE_BYTES=$(docker compose exec postgres-airflow psql -U airflow -d airflow -t -c "SELECT pg_database_size('airflow');")
if [ "$DB_SIZE_BYTES" -gt 5000000000 ]; then
  echo "WARNING: Airflow database exceeds 5GB!"
fi
```

---

## Monitoring & Logging

### Airflow Metrics

```bash
# View Airflow metrics (Statsd format if configured)
curl http://localhost:8085/metrics 2>/dev/null || echo "Metrics endpoint not enabled"

# Database metrics
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    COUNT(DISTINCT dag_id) as total_dags,
    COUNT(*) FILTER (WHERE state = 'success') as success_runs,
    COUNT(*) FILTER (WHERE state = 'failed') as failed_runs,
    COUNT(*) FILTER (WHERE state = 'running') as running_runs
  FROM dag_run
  WHERE execution_date > NOW() - INTERVAL '24 hours';
"
```

### Log Aggregation

```bash
# View all Airflow logs
docker compose logs airflow-webserver airflow-scheduler airflow-worker --tail 100 --follow

# Filter by severity
docker compose logs airflow-scheduler | grep -i error
docker compose logs airflow-worker | grep -i exception

# Task-specific logs
docker compose exec airflow-webserver ls -lhR /opt/airflow/logs/dag_id=*/

# Export logs
docker compose logs airflow-scheduler > /tmp/airflow-scheduler.log
```

### Prometheus Integration

If Level 6 (Observability) is running:

```bash
# Check Airflow metrics in Prometheus
curl 'http://localhost:9090/api/v1/query?query=airflow_dag_run_duration_seconds' | jq .

# DAG success rate
curl 'http://localhost:9090/api/v1/query?query=rate(airflow_dag_run_success_total[5m])' | jq .

# Task duration
curl 'http://localhost:9090/api/v1/query?query=airflow_task_duration_seconds' | jq .
```

---

## Troubleshooting

### Issue 1: Airflow Webserver Not Starting

**Symptoms**:
- Port 8085 not responding
- Container exits immediately
- "Database migration required" error

**Diagnosis**:
```bash
docker compose ps airflow-webserver
docker compose logs airflow-webserver --tail 100
docker compose exec postgres-airflow psql -U airflow -d airflow -c "\dt"
```

**Solutions**:
```bash
# Solution 1: Initialize database
docker compose run --rm airflow-webserver airflow db init

# Solution 2: Upgrade database
docker compose run --rm airflow-webserver airflow db upgrade

# Solution 3: Create admin user
docker compose run --rm airflow-webserver airflow users create \
  --username admin \
  --password admin \
  --firstname Admin \
  --lastname User \
  --role Admin \
  --email admin@example.com

# Solution 4: Restart services
docker compose restart airflow-webserver
```

### Issue 2: DAGs Not Appearing

**Symptoms**:
- No DAGs in UI
- "No DAGs found" message
- Import errors

**Diagnosis**:
```bash
docker compose exec airflow-scheduler airflow dags list
docker compose exec airflow-scheduler airflow dags list-import-errors
docker compose logs airflow-scheduler | grep -i "import"
```

**Solutions**:
```bash
# Solution 1: Check DAG files exist
ls -lh orchestration/airflow/dags/

# Solution 2: Check DAG syntax
docker compose exec airflow-scheduler python3 /opt/airflow/dags/daily_batch_processing.py

# Solution 3: Reparse DAGs
docker compose exec airflow-scheduler airflow dags reserialize

# Solution 4: Check AIRFLOW__CORE__DAGS_FOLDER
docker compose exec airflow-scheduler env | grep DAGS_FOLDER

# Solution 5: Restart scheduler
docker compose restart airflow-scheduler
sleep 30
docker compose exec airflow-scheduler airflow dags list
```

### Issue 3: Tasks Stuck in Queued State

**Symptoms**:
- Tasks remain "queued" indefinitely
- No task execution
- Workers not picking up tasks

**Diagnosis**:
```bash
docker compose ps airflow-worker
docker compose logs airflow-worker --tail 50
docker compose exec airflow-worker celery -A airflow.executors.celery_executor.app inspect active
```

**Solutions**:
```bash
# Solution 1: Check worker is running
docker compose ps airflow-worker
# If not running:
docker compose start airflow-worker

# Solution 2: Check Redis (Celery broker)
docker compose exec redis redis-cli PING

# Solution 3: Check worker parallelism
docker compose exec airflow-scheduler airflow config get-value celery worker_concurrency
# Increase if needed

# Solution 4: Restart worker
docker compose restart airflow-worker

# Solution 5: Clear stale tasks
docker compose exec airflow-webserver airflow tasks clear <dag_id> --start-date $(date +%Y-%m-%d) --yes
```

### Issue 4: High Database Size

**Symptoms**:
- Database > 5GB
- Slow queries
- High disk usage

**Diagnosis**:
```bash
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    pg_size_pretty(pg_database_size('airflow')) as size;
"

docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    tablename,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size
  FROM pg_tables
  WHERE schemaname = 'public'
  ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
  LIMIT 10;
"
```

**Solutions**:
```bash
# Solution 1: Clean old task instances
docker compose exec airflow-scheduler airflow db clean \
  --clean-before-timestamp "$(date -d '30 days ago' +%Y-%m-%d)" \
  --yes

# Solution 2: Vacuum database
docker compose exec postgres-airflow psql -U airflow -d airflow -c "VACUUM FULL;"

# Solution 3: Configure log retention
# Edit airflow.cfg:
# [logging]
# log_retention_days = 30

# Solution 4: Truncate old logs
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  DELETE FROM log WHERE dttm < NOW() - INTERVAL '30 days';
"
```

### Issue 5: Scheduler Lag

**Symptoms**:
- DAGs not running on schedule
- Long delay between scheduled time and actual execution
- "Scheduler heartbeat is delayed"

**Diagnosis**:
```bash
docker compose logs airflow-scheduler | grep -i "heartbeat"

docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT
    hostname,
    latest_heartbeat,
    NOW() - latest_heartbeat as lag
  FROM job
  WHERE job_type = 'SchedulerJob'
    AND state = 'running';
"
```

**Solutions**:
```bash
# Solution 1: Check scheduler resource usage
docker stats airflow-scheduler --no-stream
# If near limits, increase in docker-compose.yml

# Solution 2: Reduce DAG parsing interval
# airflow.cfg:
# [scheduler]
# dag_dir_list_interval = 300  # Increase from default

# Solution 3: Increase parallelism
docker compose exec airflow-scheduler airflow config get-value core parallelism
# Edit airflow.cfg to increase

# Solution 4: Restart scheduler
docker compose restart airflow-scheduler

# Solution 5: Check database performance
docker compose exec postgres-airflow psql -U airflow -d airflow -c "
  SELECT * FROM pg_stat_activity WHERE state = 'active';
"
```

---

## Quick Reference

### Service URLs
```
Airflow UI:      http://localhost:8085 (admin/admin)
Flower UI:       http://localhost:5555
Prometheus:      http://localhost:9090
Grafana:         http://localhost:3000
```

### Key Commands
```bash
# Start Level 5
./pipeline-manager.sh --start --level 5

# Access UI
open http://localhost:8085

# List DAGs
docker compose exec airflow-webserver airflow dags list

# Trigger DAG
docker compose exec airflow-webserver airflow dags trigger <dag_id>

# View logs
docker compose exec airflow-webserver airflow tasks logs <dag_id> <task_id> <date>

# Check status
docker compose exec airflow-webserver airflow dags list-runs -d <dag_id>

# Monitor resources
docker stats airflow-webserver airflow-scheduler airflow-worker --no-stream
```

### DAG Schedule Reference
```
daily_batch_processing:         0 2 * * *     (2 AM daily)
feature_sync:                   */15 * * * *  (Every 15 min)
feature_engineering:            0 * * * *     (Hourly)
data_quality_checks:            0 */4 * * *   (Every 4 hours)
model_performance_monitoring:   0 */2 * * *   (Every 2 hours)
```

### Database Queries
```sql
-- Recent DAG runs
SELECT dag_id, state, execution_date, start_date, end_date
FROM dag_run ORDER BY execution_date DESC LIMIT 10;

-- Failed tasks
SELECT dag_id, task_id, execution_date, state
FROM task_instance WHERE state = 'failed'
ORDER BY execution_date DESC LIMIT 10;

-- Task duration
SELECT dag_id, task_id, AVG(EXTRACT(EPOCH FROM (end_date - start_date))) as avg_seconds
FROM task_instance WHERE state = 'success'
GROUP BY dag_id, task_id ORDER BY avg_seconds DESC;
```

---

## Next Steps

1. **Level 6 - Observability**: Enable comprehensive monitoring and alerting
   - See: `docs/test-guide/LEVEL_6_OBSERVABILITY_TEST_GUIDE.md`

2. **Production Deployment**:
   - Deploy Airflow to Kubernetes with Helm
   - Configure Celery with multiple workers
   - Set up log aggregation (OpenSearch)
   - Enable alerting for DAG failures

3. **Advanced Features**:
   - Dynamic DAG generation
   - Custom operators for ML pipelines
   - Integration with external systems
   - SLA monitoring and alerts

---

**Last Updated**: 2025-01-15
**Version**: 1.0.0
**Maintainer**: MLOps Platform Team
