# Level 0: Infrastructure - Comprehensive Testing Guide

**Date**: 2025-10-31
**Status**: ✅ ALL SERVICES OPERATIONAL (8/8)
**Level**: 0 - Infrastructure Foundation

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Service Status](#service-status)
3. [MinIO (S3 Object Storage)](#minio-s3-object-storage)
4. [PostgreSQL (MLflow & Airflow)](#postgresql-mlflow--airflow)
5. [Redis (Cache & Online Features)](#redis-cache--online-features)
6. [Kafka & Zookeeper (Streaming)](#kafka--zookeeper-streaming)
7. [Monitoring & Metrics](#monitoring--metrics)
8. [Troubleshooting](#troubleshooting)

---

## Quick Start

### Start Level 0 Services

```bash
./pipeline-manager.sh --start --level 0
```

**Expected Output**:
```
✓ Level 0 started
8/8 services running
```

### Check Status

```bash
./pipeline-manager.sh -s --level 0
```

### Health Check

```bash
./pipeline-manager.sh -h --level 0
```

**Expected Result**: ✅ 17/17 checks passed

### View Service URLs

```bash
./pipeline-manager.sh -o --level 0
```

---

## Service Status

### Current Status Summary

| Service | Container Name | Status | Port(s) | Health |
|---------|---------------|--------|---------|--------|
| MinIO | `minio` | ✅ Running | 9000 (API), 9001 (Console) | ✅ Healthy |
| MinIO Setup | `minio-setup` | ✅ Completed | N/A | ✅ Buckets Created |
| PostgreSQL (MLflow) | `postgres-mlflow` | ✅ Running | 5432 | ✅ Healthy |
| PostgreSQL (Airflow) | `postgres-airflow` | ✅ Running | 5433 | ✅ Healthy |
| Redis | `redis` | ✅ Running | 6379 | ✅ Healthy |
| Redis Insight | `redis-insight` | ✅ Running | 5540 | ✅ Accessible |
| Zookeeper | `zookeeper` | ✅ Running | 2181 | ✅ Healthy |
| Kafka | `kafka` | ✅ Running | 9092 | ✅ Healthy |
| Kafka UI | `kafka-ui` | ✅ Running | 8090 | ✅ Accessible |

**Total**: 8/8 services running

---

## MinIO (S3 Object Storage)

### Overview
- **Purpose**: S3-compatible object storage for data layers, MLflow artifacts, and DVC storage
- **Version**: Latest (RELEASE.2024-10-13T13-34-11Z)
- **Access**: minioadmin / minioadmin

### Access URLs

#### MinIO Console (Web UI)
```
URL: http://localhost:9001
Username: minioadmin
Password: minioadmin
```

#### MinIO API Endpoint
```
URL: http://localhost:9000
Access Key: minioadmin
Secret Key: minioadmin
```

### Testing MinIO

#### 1. Check MinIO Health

```bash
# Health endpoint
curl http://localhost:9000/minio/health/live
```

**Expected**: HTTP 200 (empty response means healthy)

#### 2. List Buckets via Web UI

1. Open http://localhost:9001 in browser
2. Login with `minioadmin` / `minioadmin`
3. Navigate to "Buckets" section

**Expected Buckets**:
- `clinical-mlops` - Main data storage (Bronze, Silver, Gold, Features)
- `mlflow-artifacts` - MLflow model artifacts
- `dvc-storage` - DVC version control storage

#### 3. List Buckets via CLI (Inside Container)

```bash
docker compose exec minio mc ls local/
```

**Expected Output**:
```
[2025-10-31 16:51:39 UTC]     0B clinical-mlops/
[2025-10-31 16:51:39 UTC]     0B dvc-storage/
[2025-10-31 16:51:39 UTC]     0B mlflow-artifacts/
```

#### 4. Verify Bucket Policies

```bash
docker compose exec minio mc policy get local/clinical-mlops
```

**Expected**: `download` policy (public read)

### Viewing Data in MinIO

#### Using Web Console:
1. Navigate to http://localhost:9001
2. Click on a bucket (e.g., `clinical-mlops`)
3. Browse folder structure:
   - `bronze/` - Raw data (immutable)
   - `silver/` - Processed data
   - `gold/` - Aggregated data
   - `features/` - Feature datasets

#### Using MinIO Client (mc):

```bash
# List objects in clinical-mlops bucket
docker compose exec minio mc ls local/clinical-mlops/

# List bronze data
docker compose exec minio mc ls local/clinical-mlops/bronze/

# View file contents (if text-based)
docker compose exec minio mc cat local/clinical-mlops/bronze/sample.json
```

### Metrics & Monitoring

#### View MinIO Logs:
```bash
docker compose logs -f minio
```

#### Check MinIO Stats:
```bash
docker compose exec minio mc admin info local/
```

**Output Includes**:
- Storage usage
- Uptime
- Network stats
- Server version

---

## PostgreSQL (MLflow & Airflow)

### Overview
Two separate PostgreSQL instances for different purposes:
1. **postgres-mlflow**: MLflow experiment tracking and model registry
2. **postgres-airflow**: Airflow DAG metadata and task states

### Access Details

#### PostgreSQL MLflow
```
Host: localhost
Port: 5432
Database: mlflow
Username: mlflow
Password: mlflow
```

#### PostgreSQL Airflow
```
Host: localhost
Port: 5433
Database: airflow
Username: airflow
Password: airflow
```

### Testing PostgreSQL

#### 1. Test MLflow Database Connection

```bash
docker compose exec postgres-mlflow psql -U mlflow -c "SELECT version();"
```

**Expected**: PostgreSQL 15.x version string

#### 2. List Databases

```bash
docker compose exec postgres-mlflow psql -U mlflow -c "\l"
```

**Expected Output**:
```
   Name    | Owner  | Encoding
-----------+--------+----------
 mlflow    | mlflow | UTF8
 postgres  | mlflow | UTF8
 template0 | mlflow | UTF8
 template1 | mlflow | UTF8
```

#### 3. List Tables in MLflow Database

```bash
docker compose exec postgres-mlflow psql -U mlflow -d mlflow -c "\dt"
```

**Note**: Initially empty until MLflow creates tables on first use

#### 4. Check Airflow Database

```bash
docker compose exec -e PGPASSWORD=airflow postgres-airflow psql -h localhost -p 5432 -U airflow -d airflow -c "\dt"
```

### Viewing Database Data

#### Connect with psql Interactive Shell:

**MLflow Database**:
```bash
docker compose exec postgres-mlflow psql -U mlflow -d mlflow
```

**Common Queries**:
```sql
-- Once MLflow is running, check experiments
SELECT experiment_id, name, lifecycle_stage FROM experiments;

-- Check runs
SELECT run_uuid, experiment_id, status, start_time FROM runs LIMIT 10;

-- Check metrics
SELECT run_uuid, key, value FROM metrics WHERE key='accuracy' LIMIT 10;

-- Check model versions
SELECT name, version, current_stage FROM model_versions;

-- Exit
\q
```

**Airflow Database**:
```bash
docker compose exec -e PGPASSWORD=airflow postgres-airflow psql -h localhost -p 5432 -U airflow -d airflow
```

**Common Queries**:
```sql
-- Check DAGs
SELECT dag_id, is_active, last_parsed_time FROM dag;

-- Check recent task instances
SELECT dag_id, task_id, state, start_date, end_date
FROM task_instance
ORDER BY start_date DESC
LIMIT 10;

-- Check DAG runs
SELECT dag_id, execution_date, state, run_type
FROM dag_run
ORDER BY execution_date DESC
LIMIT 10;

-- Exit
\q
```

### Metrics & Monitoring

#### View PostgreSQL Logs:
```bash
# MLflow logs
docker compose logs -f postgres-mlflow

# Airflow logs
docker compose logs -f postgres-airflow
```

#### Check Database Size:
```bash
docker compose exec postgres-mlflow psql -U mlflow -c "
SELECT pg_database.datname,
       pg_size_pretty(pg_database_size(pg_database.datname)) AS size
FROM pg_database;"
```

#### Monitor Active Connections:
```bash
docker compose exec postgres-mlflow psql -U mlflow -c "
SELECT datname, count(*) as connections
FROM pg_stat_activity
GROUP BY datname;"
```

---

## Redis (Cache & Online Features)

### Overview
- **Purpose**: High-speed cache and online feature store
- **Version**: 7.4.6
- **Persistence**: RDB snapshots + AOF logs

### Access Details

```
Host: localhost
Port: 6379
Password: (none - development mode)
```

### Redis Insight (Web UI)

```
URL: http://localhost:5540
Database: localhost:6379
```

### Testing Redis

#### 1. Check Redis Connection

```bash
docker compose exec redis redis-cli PING
```

**Expected Output**: `PONG`

#### 2. Check Redis Version

```bash
docker compose exec redis redis-cli INFO server | grep redis_version
```

**Expected**: `redis_version:7.4.6`

#### 3. Test Set/Get Operations

```bash
# Set a test key
docker compose exec redis redis-cli SET test:key "Hello Level 0"

# Get the key
docker compose exec redis redis-cli GET test:key

# Delete the key
docker compose exec redis redis-cli DEL test:key
```

#### 4. Check Database Size

```bash
docker compose exec redis redis-cli DBSIZE
```

**Current**: `0` (empty, waiting for features)

### Viewing Data in Redis

#### Using Redis CLI:

```bash
# Connect to Redis CLI
docker compose exec redis redis-cli

# Common commands:
KEYS *                          # List all keys (use carefully in production)
KEYS feature:*                  # List feature keys
KEYS prediction:*               # List prediction cache keys

# View specific key
GET key_name                    # For string values
HGETALL key_name                # For hash values (features use this)

# Check key type
TYPE key_name

# Check key TTL
TTL key_name                    # Returns seconds until expiration

# Exit
exit
```

#### Using Redis Insight (GUI):

1. Open http://localhost:5540
2. Click "Add Redis Database"
3. Enter:
   - Host: `redis`
   - Port: `6379`
   - Name: `Clinical MLOps`
4. Click "Add Database"
5. Browse keys visually, view values, run commands

### Example Feature Store Queries

Once features are loaded (Level 3+), you can query them:

```bash
# List patient feature keys
docker compose exec redis redis-cli KEYS "patient:*:features"

# Get all features for a patient
docker compose exec redis redis-cli HGETALL "patient:PT00042:features"

# Get specific feature
docker compose exec redis redis-cli HGET "patient:PT00042:features" "age"

# Check feature freshness (TTL)
docker compose exec redis redis-cli TTL "patient:PT00042:features"
```

### Metrics & Monitoring

#### View Redis Info:
```bash
docker compose exec redis redis-cli INFO
```

**Key Sections**:
- `stats` - Operation counts
- `memory` - Memory usage
- `persistence` - RDB/AOF status
- `clients` - Connected clients

#### Monitor Real-Time Commands:
```bash
docker compose exec redis redis-cli MONITOR
```

**Warning**: High overhead, use only for debugging

#### Check Memory Usage:
```bash
docker compose exec redis redis-cli INFO memory | grep used_memory_human
```

#### View Slow Queries:
```bash
docker compose exec redis redis-cli SLOWLOG GET 10
```

---

## Kafka & Zookeeper (Streaming)

### Overview
- **Kafka Version**: 3.6.2
- **Zookeeper Version**: 3.8.4
- **Purpose**: Real-time event streaming for clinical data ingestion

### Access Details

#### Kafka Broker
```
Host: localhost
Port: 9092
Protocol: PLAINTEXT
```

#### Zookeeper
```
Host: localhost
Port: 2181
```

#### Kafka UI (Web Interface)
```
URL: http://localhost:8090
```

### Testing Kafka

#### 1. Check Kafka Broker Status

```bash
docker compose exec kafka kafka-broker-api-versions --bootstrap-server localhost:9092
```

**Expected**: List of API versions (indicates broker is responsive)

#### 2. List Topics

```bash
docker compose exec kafka kafka-topics --bootstrap-server localhost:9092 --list
```

**Expected Topics** (created by Level 1):
- `clinical-events`
- `lab-results`
- `adverse-events`
- `dlq-clinical`
- `dlq-lab`

**Note**: If empty, topics will be created when Level 1 starts

#### 3. Create a Test Topic

```bash
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --create \
  --topic test-topic \
  --partitions 3 \
  --replication-factor 1
```

#### 4. Describe a Topic

```bash
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic test-topic
```

**Output Shows**:
- Partition count
- Replication factor
- Leader assignments
- ISR (In-Sync Replicas)

### Viewing Kafka Data

#### Using Kafka UI (Web Interface):

1. Open http://localhost:8090
2. Navigate to "Topics"
3. Click on a topic (e.g., `clinical-events`)
4. View:
   - **Messages**: Live message viewing
   - **Consumers**: Consumer group details
   - **Configuration**: Topic settings
   - **Partitions**: Partition distribution

#### Using CLI - Produce Test Messages:

```bash
# Produce a test message
docker compose exec kafka kafka-console-producer \
  --bootstrap-server localhost:9092 \
  --topic test-topic

# Type messages (press Ctrl+C to exit):
{"patient_id": "TEST001", "event": "test"}
{"patient_id": "TEST002", "event": "test2"}
```

#### Using CLI - Consume Messages:

```bash
# Consume from beginning
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic test-topic \
  --from-beginning

# Consume from latest (real-time)
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic test-topic

# Consume with key and timestamp
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic clinical-events \
  --from-beginning \
  --property print.key=true \
  --property print.timestamp=true
```

**Press Ctrl+C to stop consuming**

### Watching Live Data Streams

#### Real-Time Message Monitoring:

```bash
# Monitor clinical events in real-time
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic clinical-events \
  --property print.timestamp=true
```

**Keep this running in a separate terminal to watch data flow**

#### Consumer Group Monitoring:

```bash
# List consumer groups
docker compose exec kafka kafka-consumer-groups \
  --bootstrap-server localhost:9092 \
  --list

# Describe consumer group (shows lag)
docker compose exec kafka kafka-consumer-groups \
  --bootstrap-server localhost:9092 \
  --group clinical-consumers \
  --describe
```

**Output Shows**:
- Current offset
- Log end offset
- Lag (messages behind)
- Consumer ID
- Host

### Metrics & Monitoring

#### View Kafka Logs:
```bash
docker compose logs -f kafka
```

#### View Zookeeper Logs:
```bash
docker compose logs -f zookeeper
```

#### Check Kafka Cluster Info:
```bash
docker compose exec kafka kafka-metadata --bootstrap-server localhost:9092 --describe --all
```

#### Monitor Topic Growth:

```bash
# Get high water marks for all partitions
docker compose exec kafka kafka-run-class kafka.tools.GetOffsetShell \
  --broker-list localhost:9092 \
  --topic clinical-events
```

---

## Monitoring & Metrics

### Service Health Summary

```bash
# Quick health check all services
./pipeline-manager.sh -h --level 0
```

### Container Resource Usage

```bash
# View CPU/Memory usage
docker stats --no-stream minio postgres-mlflow postgres-airflow redis kafka zookeeper
```

**Output**:
```
CONTAINER           CPU %    MEM USAGE / LIMIT    MEM %    NET I/O
minio              0.50%    150MiB / 16GiB       0.91%    1.2kB / 890B
postgres-mlflow    0.10%    45MiB / 16GiB        0.27%    2.1kB / 1.5kB
postgres-airflow   0.08%    42MiB / 16GiB        0.25%    1.8kB / 1.2kB
redis              0.20%    8MiB / 16GiB         0.05%    650B / 420B
kafka              2.10%    512MiB / 16GiB       3.12%    5.2kB / 3.8kB
zookeeper          0.15%    85MiB / 16GiB        0.52%    1.1kB / 890B
```

### Network Connectivity

```bash
# Test connectivity between services
docker compose exec kafka ping -c 3 zookeeper
docker compose exec redis ping -c 3 postgres-mlflow
```

### View All Infrastructure Logs

```bash
# Follow logs from all Level 0 services
docker compose logs -f minio postgres-mlflow postgres-airflow redis kafka zookeeper
```

### Export Metrics

```bash
# MinIO metrics (Prometheus format)
curl http://localhost:9000/minio/v2/metrics/cluster

# Redis metrics
docker compose exec redis redis-cli --csv INFO stats > redis-stats.csv
```

---

## Troubleshooting

### Common Issues

#### 1. MinIO Not Accessible

**Symptoms**: Cannot access MinIO console or buckets

**Solution**:
```bash
# Check MinIO is running
docker compose ps minio

# Check MinIO logs
docker compose logs minio

# Restart MinIO
docker compose restart minio

# Verify health
curl http://localhost:9000/minio/health/live
```

#### 2. PostgreSQL Connection Refused

**Symptoms**: Cannot connect to PostgreSQL

**Solution**:
```bash
# Check PostgreSQL is running
docker compose ps postgres-mlflow

# Check logs for errors
docker compose logs postgres-mlflow

# Test connection
docker compose exec postgres-mlflow pg_isready -U mlflow

# Restart if needed
docker compose restart postgres-mlflow
```

#### 3. Redis Connection Timeout

**Symptoms**: Redis CLI hangs or times out

**Solution**:
```bash
# Check Redis is running
docker compose ps redis

# Check Redis logs
docker compose logs redis

# Test ping
docker compose exec redis redis-cli PING

# Restart if needed
docker compose restart redis
```

#### 4. Kafka Broker Not Ready

**Symptoms**: Cannot list topics or connect

**Solution**:
```bash
# Check Kafka and Zookeeper
docker compose ps kafka zookeeper

# Check Kafka logs (look for "started (kafka.server.KafkaServer)")
docker compose logs kafka | grep started

# Verify Zookeeper is healthy
docker compose exec zookeeper zkServer.sh status

# Restart in order
docker compose restart zookeeper
sleep 10
docker compose restart kafka
```

#### 5. Port Conflicts

**Symptoms**: Services fail to start with "port already in use"

**Solution**:
```bash
# Check which process is using the port
sudo lsof -i :9001   # MinIO console
sudo lsof -i :5432   # PostgreSQL
sudo lsof -i :6379   # Redis
sudo lsof -i :9092   # Kafka

# Kill conflicting process
sudo kill -9 <PID>

# Or use different ports in docker-compose.yml
```

### Full Reset

If all else fails, completely reset Level 0:

```bash
# Stop and remove everything
./pipeline-manager.sh --clean --level 0

# Wait for confirmation, then type 'yes'

# Start fresh
./pipeline-manager.sh --start --level 0
```

---

## Quick Reference Commands

### Start/Stop/Status

```bash
# Start Level 0
./pipeline-manager.sh --start --level 0

# Check status
./pipeline-manager.sh -s --level 0

# Health check
./pipeline-manager.sh -h --level 0

# View logs
./pipeline-manager.sh -l --level 0

# Stop (preserves data)
docker compose stop minio postgres-mlflow postgres-airflow redis kafka zookeeper

# Stop and remove (data loss!)
./pipeline-manager.sh --stop --level 0
```

### MinIO Quick Commands

```bash
# List buckets
docker compose exec minio mc ls local/

# Access console
open http://localhost:9001
```

### PostgreSQL Quick Commands

```bash
# Connect to MLflow DB
docker compose exec postgres-mlflow psql -U mlflow -d mlflow

# Connect to Airflow DB
docker compose exec -e PGPASSWORD=airflow postgres-airflow psql -h localhost -p 5432 -U airflow -d airflow
```

### Redis Quick Commands

```bash
# Ping Redis
docker compose exec redis redis-cli PING

# Count keys
docker compose exec redis redis-cli DBSIZE

# Access Redis Insight
open http://localhost:5540
```

### Kafka Quick Commands

```bash
# List topics
docker compose exec kafka kafka-topics --bootstrap-server localhost:9092 --list

# Consume messages
docker compose exec kafka kafka-console-consumer --bootstrap-server localhost:9092 --topic clinical-events --from-beginning

# Access Kafka UI
open http://localhost:8090
```

---

## Next Steps

Once Level 0 is verified and operational:

1. **Proceed to Level 1**: Data Ingestion
   ```bash
   ./pipeline-manager.sh --start --level 1
   ```

2. **Monitor Infrastructure**: Keep an eye on resource usage
   ```bash
   docker stats
   ```

3. **Backup Strategy**: Set up regular backups for PostgreSQL and MinIO data

4. **Security Hardening**: Change default passwords in production

---

## Summary

### ✅ Level 0 Complete Checklist

- ✅ All 8 services running
- ✅ MinIO accessible with 3 buckets created
- ✅ PostgreSQL (MLflow & Airflow) ready
- ✅ Redis operational
- ✅ Kafka & Zookeeper streaming ready
- ✅ All health checks passing (17/17)
- ✅ Web UIs accessible:
  - MinIO Console: http://localhost:9001
  - Redis Insight: http://localhost:5540
  - Kafka UI: http://localhost:8090

### Service URLs Summary

| Service | URL | Credentials |
|---------|-----|-------------|
| MinIO Console | http://localhost:9001 | minioadmin / minioadmin |
| Redis Insight | http://localhost:5540 | N/A (add localhost:6379) |
| Kafka UI | http://localhost:8090 | N/A |
| MinIO API | http://localhost:9000 | minioadmin / minioadmin |
| PostgreSQL MLflow | localhost:5432 | mlflow / mlflow |
| PostgreSQL Airflow | localhost:5433 | airflow / airflow |
| Redis | localhost:6379 | No password |
| Kafka Broker | localhost:9092 | No auth |

---

**Level 0 Infrastructure is fully operational and ready for Level 1 (Data Ingestion)!**

**Report Generated**: 2025-10-31
**Status**: ✅ READY FOR NEXT LEVEL
