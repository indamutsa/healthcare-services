# Clinical Trials MLOps Platform - Project Guide

!IMPORTANT: ALWAYS, START BY PLANNING TODO, CHECK THEM OUT AS YOU COMPLETE

**Version**: 2.0 | **Updated**: October 2025
**Status**: Levels 0-7 Done | Level 8 Planned

---

## Vision & Architecture

### Primary Vision
Modular, level-based MLOps platform managing synthetic clinical trial data from ingestion through real-time ML predictions, designed with HIPAA-style practices (anonymised IDs, audit logging); synthetic data only.

### Core Principles
- **Layered Hierarchy**: 8 progressive levels, each depending only on lower levels
- **Immutable Data**: Bronze → Silver → Gold with full lineage tracking
- **Dual-Store Pattern**: MinIO (offline training) + Redis (online serving)
- **Service Mesh Ready**: Health checks, structured logging, metrics endpoints
- **Domain-Driven**: Clear bounded contexts (Ingestion, Processing, Features, ML, Orchestration, Observability, Platform)

---

## Implementation Status

| Level | Name | Key Services | Status |
|-------|------|--------------|--------|
| **0** | Infrastructure | MinIO, PostgreSQL, Redis, Kafka, Zookeeper | ✅ Done |
| **1** | Data Ingestion | Kafka, IBM MQ, Clinical Data Gateway, Lab Results Processor | ✅ Done |
| **2** | Data Processing | Spark (master/worker), streaming/batch jobs | ✅ Done |
| **3** | Feature Engineering | Feature service, offline/online stores, sync utilities | ✅ Done |
| **4** | ML Pipeline | MLflow, training jobs, serving API, Redis cache | ✅ Done |
| **5** | Orchestration | Airflow (init, scheduler, webserver, DAGs) | ✅ Done |
| **6** | Observability | Prometheus, Grafana, Monitoring Service, OpenSearch, Data Prepper, Filebeat | ✅ Done |
| **7** | Platform | ArgoCD, K8s manifests, Istio, Argo Rollouts, Kustomize overlays | ✅ Done |
| **8** | Security | Metasploit, Burp Suite, OWASP ZAP, Trivy | 📋 Planned |

---

## Level Details

### Level 0: Infrastructure
**Storage, messaging, caching foundation**

**Services**: MinIO (S3-compatible storage), PostgreSQL (`postgres-mlflow`, `postgres-airflow`), Redis (cache + online features), Kafka + Zookeeper (streaming), Kafka UI, Redis Insight

**Storage Architecture**:
- MinIO: `bronze/`, `silver/`, `gold/`, `features/`, `mlflow/`
- PostgreSQL: `mlflow_db`, `airflow_db`
- Redis: `features:*`, `predictions:*`, `sessions:*`

### Level 1: Data Ingestion
**Capture clinical data from multiple sources**

**Services**: Clinical Data Gateway (Java/Spring Boot), Lab Results Processor (Java/Spring Boot), Kafka producers/consumers, IBM MQ

**Capabilities**: Payload validation, topic/queue routing, Bronze persistence (immutable Parquet), dead letter queues, correlation IDs

**Endpoints**:
- Clinical Data Gateway (`http://localhost:8082`): `POST /api/clinical/data`, `GET /actuator/health`
- Lab Results Processor (`http://localhost:8083`): `GET /actuator/health`

**Kafka Topics**: `patient-vitals`, `lab-results`, `medications`, `adverse-events`

### Level 2: Data Processing
**Transform Bronze → Silver → Gold**

**Services**: Spark Master, Spark Worker, streaming jobs, batch jobs

**Capabilities**: Real-time Kafka streaming, batch ETL, data quality validation, deduplication, date partitioning, schema evolution

**Processing**: Bronze (raw) → Silver (cleaned, validated, standardized) → Gold (aggregated, analytics-ready)

**Spark UI**: http://localhost:8080 (Master), http://localhost:8081 (Worker)

### Level 3: Feature Engineering
**Generate features for ML**

**Services**: Feature Engineering Service, Offline Store (MinIO Parquet), Online Store (Redis), comparison/sync utilities

**Feature Categories**:
- Temporal: rolling windows, lag features, trends
- Clinical: vitals, labs, medications, adverse events
- Contextual: sites, demographics, compliance

**Dual-Store**:
- **Offline**: Historical features (Parquet, point-in-time correct) for training
- **Online**: Real-time features (Redis hashes) for serving

**Commands**:
```bash
./pipeline-manager.sh --compare-stores [DATE] --level 3
./pipeline-manager.sh --query-offline-features [DATE] --level 3
./pipeline-manager.sh --query-online-features [PATIENT_ID] --level 3
```

### Level 4: ML Pipeline
**Train, register, serve models**

**Services**: MLflow (tracking + registry on `http://localhost:5050`), training jobs (`applications/ml-training/`), serving API (FastAPI on `http://localhost:8000`), Redis prediction cache

**Target**: Binary classification for `adverse_event_24h` (model registry name: `adverse-event-predictor`), trained on synthetic data (`applications/ml-training/configs/model_config.yaml`).

**Serving API** (`http://localhost:8000`):
- `POST /v1/predict` - Model inference
- `GET /health`, `GET /ready`, `GET /metrics`, `GET /models`

**Training Pipeline**: Feature retrieval → validation → temporal train/val/test split → training (Logistic Regression, Random Forest, XGBoost, Neural Network/PyTorch, Soft-Voting Ensemble) → MLflow logging → registration

**Caching**: `prediction:{model}:{version}:{patient}:{feature_hash}` (5min TTL)

### Level 5: Orchestration
**Automate workflows**

**Services**: Airflow (init, scheduler, webserver)

**DAGs** (`orchestration/airflow/dags/`):
- `data_pipeline.py`
- `data_quality.py`
- `feature_backfill.py`
- `feature_engineering_pipeline.py`
- `feature_engineering_schedule.py`
- `model_monitoring.py`
- `scheduled_retraining.py`

**Access**: http://localhost:8085 (credentials configured via `.env` / Airflow init)

**Status**: Done

### Level 6: Observability
**Metrics, dashboards, and log analytics**

**Services**: Prometheus (`http://localhost:9090`), Grafana (`http://localhost:3000`), Monitoring Service (FastAPI on `http://localhost:8001`), OpenSearch (`http://localhost:9200`), OpenSearch Dashboards (`http://localhost:5601`), Data Prepper, Filebeat, Redis/Postgres/Kafka/Node/cAdvisor exporters

**Status**: Done

### Level 7: Platform Engineering
**Kubernetes & GitOps**

**Artifacts** (`gitops-deployment/`): Kubernetes manifests, ArgoCD applications, Istio Gateway/VirtualServices/DestinationRules, Argo Rollouts, Kustomize overlays (dev/staging/prod), HPA, PDB, NetworkPolicies, ServiceMonitors

**Status**: Done

---

## Data Flow

```
Clinical Sites → Clinical Data Gateway / Kafka Producer → [IBM MQ, Kafka] → Consumers → MinIO Bronze
    → Spark Processing → MinIO Silver/Gold → Feature Engineering
    → [Offline Store (MinIO), Online Store (Redis)]
    → ML Training (MLflow) → Model Registry → Serving API → Predictions
    → Airflow Orchestration + Prometheus/Grafana/OpenSearch Observability
```

**Data Layers**:
- **Bronze**: Raw Parquet/JSON, immutable audit trail
- **Silver**: Cleaned Parquet, standardized, analytics-ready
- **Gold**: Aggregated Parquet, business metrics, reporting
- **Features**: Parquet (offline) + Redis (online) for ML training and serving

---

## Tech Stack

**Languages**: Python 3.11+, Java (Spring Boot), Bash
**Backend**: FastAPI (model-serving, monitoring-service), Spring Boot (clinical-data-gateway, lab-results-processor)
**Infrastructure**: Docker 24+, Docker Compose v2, Kubernetes 1.28+
**Databases**: PostgreSQL 15, Redis 7, MinIO
**Processing**: Spark 3.5, Kafka 3.6, IBM MQ, Parquet
**ML**: Logistic Regression (scikit-learn), Random Forest (scikit-learn), XGBoost, Neural Network (PyTorch), Soft-Voting Ensemble
**MLOps**: MLflow
**Orchestration**: Airflow 2.8
**Observability**: Prometheus, Grafana, OpenSearch, Data Prepper, Filebeat
**Platform**: ArgoCD, Istio, Argo Rollouts, Kustomize
**Security** (planned): Metasploit, Burp Suite, OWASP ZAP, Trivy
**Testing**: pytest, unittest (Airflow DAGs), Maven (`mvn test`)

---

## Getting Started

### Prerequisites
- OS: Linux (Ubuntu 22.04+), macOS 13+, Windows WSL2
- Docker 24+, Docker Compose v2
- Python 3.11+
- RAM: 16GB min (32GB recommended)
- Storage: 50GB
- CPU: 4+ cores

### Quick Start
```bash
# Copy environment template
cp .env.template .env

# Make pipeline manager executable
chmod +x pipeline-manager.sh

# Start infrastructure only
./pipeline-manager.sh --start --level 0

# Start ML pipeline (Levels 0-4)
./pipeline-manager.sh --start --level 4

# Health check
./pipeline-manager.sh --health-check --level 4

# View all info
./pipeline-manager.sh -vhso --level 4
```

### Admin Consoles
- MinIO: http://localhost:9001 (`<S3_ACCESS_KEY>` / `<S3_SECRET_KEY>`, see `.env` / `.env.template`)
- Kafka UI: http://localhost:8090
- Redis Insight: http://localhost:5540
- Spark Master: http://localhost:8080
- Spark Worker: http://localhost:8081
- MLflow: http://localhost:5050
- Airflow: http://localhost:8085 (credentials in `.env` / Airflow init)
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000 (credentials in `.env` / compose config)
- OpenSearch Dashboards: http://localhost:5601

---

## Pipeline Manager Guide

### Command Structure
```bash
./pipeline-manager.sh [COMMAND] [FLAGS] --level <0-6>
```

### Management Commands (Mutually Exclusive)
- `--start` - Start level + dependencies
- `--stop` - Stop level (⚠️ removes volumes)
- `--restart-rebuild` - Rebuild images and restart
- `--clean` - Full cleanup (services, volumes, images)

### Information Flags (Composable)
- `-v, --visualize` - Show architecture diagrams
- `-h, --health-check` - Run health probes
- `-l, --logs` - Tail service logs
- `-o, --open` - Display service URLs
- `-s, --summary` - Show container status
- `-d, --stats` - Show data statistics (Level 1+)
- `--debug-level N` - Run cascading debug commands (`0-6`)

**Examples**:
```bash
# Combined flags
./pipeline-manager.sh -vhso --level 4

# Rebuild specific level
./pipeline-manager.sh --restart-rebuild --level 3

# Trigger on-demand ML training
./pipeline-manager.sh --run-training --level 4

# Clean all compose-managed levels (0-6)
./pipeline-manager.sh --clean --level 6
```

### Level 3 Feature Store & Level 4 ML Utilities
```bash
--compare-stores [DATE]           # Compare offline vs online (--level 3)
--query-offline-features [DATE]   # Query Parquet features (--level 3)
--query-online-features [ID]      # Query Redis features (--level 3)
--monitor-feature-pipeline [DATE] # End-to-end health check (--level 3)
--inspect-feature-volume [NAME]   # Inspect Docker volumes (--level 3)
--run-training                    # Run on-demand ML training (--level 4)
```

---

## Testing & Validation

### Quick Validation
```bash
# Unit tests (local, no Docker required)
pytest tests/unit -v

# Health checks (running stack)
./pipeline-manager.sh --health-check --level 4

# Test ingestion (Clinical Data Gateway)
curl http://localhost:8082/actuator/health

# Test model serving
curl http://localhost:8000/health
curl -X POST http://localhost:8000/v1/predict \
  -H "Content-Type: application/json" \
  -d '{"model_name":"adverse-event-predictor","patient_id":"TEST_001"}'
```

---

## Development Workflow

### Project Structure
```
healthcare-services/
├── .env.template                # Environment template
├── pipeline-manager.sh          # Main orchestration
├── docker-compose.yml           # Service definitions (Levels 0-6)
├── applications/                # 9 microservices
│   ├── clinical-data-gateway/   # REST API (Java / Spring Boot, 8082:8080)
│   ├── feature-engineering/     # Feature pipeline (Python / PySpark)
│   ├── kafka-consumer/          # Kafka -> MinIO bronze consumer (Python)
│   ├── kafka-producer/          # Synthetic event producer (Python)
│   ├── lab-results-processor/   # IBM MQ lab consumer (Java / Spring Boot, 8083:8081)
│   ├── ml-training/             # ML training (Python)
│   ├── model-serving/           # Serving API (Python / FastAPI, 8000:8000)
│   ├── monitoring-service/      # Prometheus metrics API (Python / FastAPI, 8001:8000)
│   └── spark-processor/         # Bronze/Silver/Gold ETL (Python / PySpark)
├── archive/                     # Archived legacy scripts
├── config/                      # Service configs
├── docs/                        # Documentation
├── gitops-deployment/           # Level 7 Kubernetes/ArgoCD/Istio/Rollouts
├── monitoring/                  # Level 6 Prometheus/Grafana/OpenSearch configs
├── notebooks/                   # Notebooks
├── operations/                  # Data generators and helpers
├── orchestration/
│   ├── airflow/dags/            # Level 5 Airflow DAGs
│   └── kubeflow/                # Kubeflow pipeline definitions
├── scripts/                     # Modular level scripts
├── test-data/                   # Sample test payloads
└── tests/                       # Unit, integration, e2e tests
```

### Code Standards
**Python**: PEP 8, ruff (linter), black (formatter), mypy (types), Google-style docstrings
**Java**: Spring Boot / Maven conventions
**Docker**: Multi-stage builds, HEALTHCHECK directive
**Bash**: ShellCheck, `set -euo pipefail`

### Git Workflow
**Branches**: `feature/`, `fix/`, `docs/`, `refactor/`, `test/`, `chore/`
**Commits**: Conventional Commits (`feat:`, `fix:`, `docs:`, etc.)

### Development Cycle
```bash
# Start level
./pipeline-manager.sh --start --level 3

# Make changes in applications/

# Rebuild
./pipeline-manager.sh --restart-rebuild --level 3

# Check health/logs
./pipeline-manager.sh -hl --level 3
```

### Privacy & Data Handling Practices
Designed with HIPAA-style practices (anonymised IDs, audit logging); synthetic data only:
- Never log patient identifiers (use correlation IDs)
- Audit data access (timestamp, user, action, resource)
- Load credentials from environment variables (`.env`), never hardcode secrets
- Follow retention policies across Bronze, Silver, and Gold layers

---

## Troubleshooting

### Common Issues

**Services Won't Start**:
```bash
# Check port conflicts
netstat -tuln | grep -E ':(9001|5432|6379|9092|8080)'
# Kill conflicting processes
sudo lsof -ti :9000 | xargs sudo kill -9
# Clean Docker
docker system prune -a --volumes
```

**Data Not Flowing**:
```bash
# Check Kafka topics
docker compose exec kafka kafka-topics --list --bootstrap-server localhost:9092
# Check consumer lag
docker compose exec kafka kafka-consumer-groups --describe --group clinical-consumer-group --bootstrap-server localhost:9092
# Restart Spark
docker compose restart spark-master spark-worker
```

**Feature Store Inconsistencies**:
```bash
# Compare stores
./pipeline-manager.sh --compare-stores $(date +%Y-%m-%d) --level 3
# Clear and resync
docker compose exec redis redis-cli FLUSHDB && docker compose restart feature-engineering
```

**Model Serving Errors**:
```bash
# Check health
curl http://localhost:8000/health && curl http://localhost:8000/ready
# View logs
docker compose logs model-serving
# Restart
docker compose restart model-serving
```

### Debugging Tools
```bash
# Bash into container
docker compose exec <service> bash

# Test connectivity
docker compose exec <service> ping <other-service>

# Query PostgreSQL (credentials from .env)
docker compose exec postgres-mlflow psql -U <MLFLOW_DB_USER> -d mlflow_db -c "SELECT * FROM experiments;"

# Browse Redis
docker compose exec redis redis-cli KEYS "feature:*"

# List MinIO objects
docker compose exec minio mc ls local/bronze/
```

---

## Roadmap

### Completed (Levels 0-7)
- ✅ **Level 0 - Infrastructure**: MinIO, PostgreSQL, Redis, Kafka, Zookeeper, UIs
- ✅ **Level 1 - Data Ingestion**: Kafka producer/consumer, IBM MQ, Spring Boot gateway & lab processor
- ✅ **Level 2 - Data Processing**: Spark streaming and batch Bronze → Silver → Gold jobs
- ✅ **Level 3 - Feature Engineering**: Offline (MinIO) and online (Redis) feature stores + CLI utilities
- ✅ **Level 4 - ML Pipeline**: MLflow tracking/registry, 5-model training pipeline, FastAPI serving with Redis cache
- ✅ **Level 5 - Orchestration**: Airflow scheduler, webserver, and 7 pipeline DAGs
- ✅ **Level 6 - Observability**: Prometheus, Grafana, Monitoring Service, OpenSearch, Data Prepper, Filebeat, exporters
- ✅ **Level 7 - Platform Engineering**: Kubernetes manifests, ArgoCD GitOps, Istio mesh, Argo Rollouts, Kustomize overlays, HPA/PDB/NetworkPolicies/ServiceMonitors

### Planned (Level 8)
- 📋 **Level 8 - Security Testing**:
  - Integrate SAST/DAST (OWASP ZAP, Trivy)
  - Deploy penetration testing scenarios (Metasploit, Burp Suite)
  - Establish vulnerability management and security hardening checks (synthetic data environment)

---

## Useful Commands

### Docker Compose
```bash
docker compose up -d                          # Start services
docker compose --profile data-ingestion up -d # Start specific profile
docker compose ps                             # List containers
docker compose logs -f <service>              # Tail logs
docker compose restart <service>              # Restart
docker compose down [-v]                      # Stop [and remove volumes]
```

### Kafka
```bash
# Inside kafka container
kafka-topics --list --bootstrap-server localhost:9092
kafka-topics --describe --topic <topic> --bootstrap-server localhost:9092
kafka-console-consumer --bootstrap-server localhost:9092 --topic <topic> --from-beginning
kafka-consumer-groups --describe --group <group> --bootstrap-server localhost:9092
```

### Redis
```bash
# Inside redis-cli
PING                                # Test connection
SCAN 0 MATCH feature:* COUNT 100    # Scan keys
HGETALL <key>                       # Get hash
TTL <key>                           # Get TTL
DBSIZE                              # Count keys
INFO                                # Server info
```

### PostgreSQL
```bash
# Inside psql
\l          # List databases
\c <db>     # Connect to database
\dt         # List tables
\d <table>  # Describe table
```

### MinIO
```bash
# Using mc (MinIO Client)
mc ls local/bronze/                      # List objects
mc cp file local/bronze/                 # Upload
mc cp local/bronze/file /path/           # Download
```

### Spark
```bash
spark-submit --master spark://spark-master:7077 script.py
pyspark                                  # PySpark shell
spark-sql -e "SELECT * FROM table;"      # Spark SQL
```

### MLflow
```bash
mlflow ui --backend-store-uri "postgresql://<USER>:<PASSWORD>@localhost:5432/mlflow_db"
mlflow models serve -m "models:/adverse-event-predictor/Production" -p 5001
```

### Airflow
```bash
airflow dags list                                    # List DAGs
airflow dags trigger <dag-id>                        # Trigger DAG
airflow dags pause/unpause <dag-id>                  # Pause/unpause
airflow tasks test <dag-id> <task-id> <exec-date>    # Test task
```

---

## Port Reference

| Port | Service | Purpose |
|------|---------|---------|
| 5432 | PostgreSQL (MLflow) | MLflow metadata store |
| 5433 | PostgreSQL (Airflow) | Airflow metadata store |
| 6379 | Redis | Online features + cache |
| 5540 | Redis Insight | Redis GUI |
| 9000 | MinIO S3 API | Object storage |
| 9001 | MinIO Console | MinIO web UI |
| 9092 | Kafka | Kafka broker |
| 2181 | Zookeeper | Kafka coordination |
| 8090 | Kafka UI | Kafka web UI |
| 1414 | IBM MQ | Queue manager |
| 9443 | IBM MQ Console | IBM MQ web console |
| 8082 | Clinical Data Gateway | Data ingestion API (Java/Spring Boot) |
| 8083 | Lab Results Processor | Lab results consumer (Java/Spring Boot) |
| 8080 | Spark Master | Spark web UI |
| 7077 | Spark Master | Spark cluster RPC |
| 8081 | Spark Worker | Spark Worker web UI |
| 5050 | MLflow | Experiment tracking & registry UI |
| 8000 | Model Serving | Prediction endpoint (FastAPI) |
| 8085 | Airflow Webserver | Airflow UI |
| 8001 | Monitoring Service | Prometheus metrics endpoint (FastAPI) |
| 9090 | Prometheus | Metrics & alerting |
| 3000 | Grafana | Dashboards |
| 9200 | OpenSearch | Log storage & search API |
| 5601 | OpenSearch Dashboards | Log analytics UI |

---

## Security Configuration

**Authentication**: JWT, username/password via `.env` for local consoles, mTLS (Istio in Level 7)
**Authorization**: RBAC (Admin, Data Scientist, Operator, Viewer)
**Encryption**: TLS 1.3 (external), encryption at rest in Kubernetes deployments
**Audit**: Access logging with correlation IDs
**Network**: Docker network isolation, Kubernetes NetworkPolicies
**Data Handling**: Designed with HIPAA-style practices (anonymised IDs, audit logging); synthetic data only

---

## Resources

**Documentation**:
- [Apache Spark](https://spark.apache.org/docs/latest/)
- [Apache Kafka](https://kafka.apache.org/documentation/)
- [Apache Airflow](https://airflow.apache.org/docs/)
- [MLflow](https://mlflow.org/docs/latest/)
- [FastAPI](https://fastapi.tiangolo.com/)
- [Docker Compose](https://docs.docker.com/compose/)

**Guides**:
- Docs index: `docs/README.md`
- Detailed testing: `docs/testing/LEVEL0-4_TEST_GUIDE.md`
- Architecture: `docs/architecture/system-overview.md`
- Troubleshooting: `docs/troubleshooting/`

---

**For issues**: Check logs (`./pipeline-manager.sh -l --level <N>`), consult troubleshooting section, or create issue in project repository.
