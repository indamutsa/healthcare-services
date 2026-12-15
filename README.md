# Clinical Trials MLOps Platform

[![CI](https://github.com/indamutsa/healthcare-services/actions/workflows/ci.yml/badge.svg)](https://github.com/indamutsa/healthcare-services/actions/workflows/ci.yml)

Level-based clinical trials MLOps platform covering ingestion, Spark ETL, dual feature stores, MLflow training/serving, Airflow orchestration, observability, and GitOps deployment.
The ML pipeline trains a binary classifier to predict `adverse_event_24h` (whether a patient will experience an adverse event in the next 24 hours).
All pipelines and models run on synthetic clinical trial data (`applications/ml-training/configs/model_config.yaml`), designed with HIPAA-style practices (anonymised IDs, audit logging); synthetic data only.

**Architecture:** Start with [`docs/architecture/system-overview.md`](docs/architecture/system-overview.md) (primary architecture doc); additional design placeholders live at [`docs/architecture/data_flow.md`](docs/architecture/data_flow.md), [`docs/architecture/message-flows.md`](docs/architecture/message-flows.md), [`docs/architecture/mlops_architecture.md`](docs/architecture/mlops_architecture.md), [`docs/architecture/model_lifecycle.md`](docs/architecture/model_lifecycle.md), and [`docs/architecture/queue-design.md`](docs/architecture/queue-design.md).

**Status:** Levels 0–7 done, Level 8 planned, Level 9 (AI Assistant) new.

## Table of Contents
- [Platform Overview](#platform-overview)
- [Level-Based Architecture](#level-based-architecture)
- [Models](#models)
- [Data Flow](#data-flow)
- [Getting Started](#getting-started)
- [Managing the Pipeline](#managing-the-pipeline)
- [Operational Dashboards](#operational-dashboards)
- [Running Tests](#running-tests)
- [Developer Toolkit](#developer-toolkit)
- [Roadmap](#roadmap)
- [Contributing](#contributing)

## Platform Overview
The platform orchestrates synthetic clinical trial data through modular Docker Compose profiles and Kubernetes/GitOps manifests. Levels build on each other—starting a higher level automatically includes all dependencies below it so you can iterate on a single capability without hand-managing the entire stack.

Key foundations:
- Container-native workflow with Docker Compose profiles (`docker-compose.yml`)
- Hierarchical orchestration via `pipeline-manager.sh`
- Consistent data lifecycle across Bronze, Silver, Gold, offline/online feature, and prediction layers
- GitOps manifests, Kustomize overlays, Istio, and Argo Rollouts under `gitops-deployment/`

## Level-Based Architecture

| Level | Name | Key Services | Compose Profile | Status |
| ----- | ---- | ------------ | ---------------- | ------ |
| 0 | Infrastructure | MinIO, PostgreSQL (`postgres-mlflow`, `postgres-airflow`), Redis, Kafka, Zookeeper, Kafka UI, Redis Insight | *(base)* | Done |
| 1 | Data Ingestion | Kafka producer/consumer, IBM MQ, Clinical Data Gateway (Spring Boot), Lab Results Processor (Spring Boot) | `data-ingestion` | Done |
| 2 | Data Processing | Spark master/worker, streaming and batch jobs | `data-processing` | Done |
| 3 | Feature Engineering | Feature engineering service, offline (MinIO) + online (Redis) feature stores, comparison utilities | `features` | Done |
| 4 | ML Pipeline | MLflow tracking server, training jobs, model serving API (FastAPI) with Redis cache | `ml-pipeline` | Done |
| 5 | Orchestration | Airflow init, webserver, scheduler, DAGs | `orchestration` | Done |
| 6 | Observability | Prometheus, Grafana, Monitoring Service (FastAPI), OpenSearch, OpenSearch Dashboards, Data Prepper, Filebeat, exporters | `observability` | Done |
| 7 | Platform Engineering | Kubernetes manifests, ArgoCD, Istio mesh, Argo Rollouts, Kustomize overlays (`gitops-deployment/`) | *(Kubernetes/GitOps)* | Done |
| 8 | Security Testing | Active penetration testing and security harness | — | Planned |
| 9 | AI Assistant | Clinical RAG + text-to-SQL agent (LangGraph), pgvector, LiteLLM, Langfuse, MCP server | `rag` | New |

> Levels 0–7 are done; Level 8 is planned; Level 9 (AI Assistant) is new.

## Models
Configured in [`applications/ml-training/configs/model_config.yaml`](applications/ml-training/configs/model_config.yaml) for binary classification on `adverse_event_24h` (registered in MLflow as `adverse-event-predictor`):
- **Logistic Regression** (baseline, L2-regularised, balanced class weights)
- **Random Forest** (100 trees, max depth 10, balanced class weights)
- **XGBoost** (primary model, `binary:logistic`, AUC evaluation with early stopping)
- **Neural Network** (PyTorch MLP: `[256, 128, 64]` hidden layers, ReLU, dropout 0.3, sigmoid output)
- **Soft-Voting Ensemble** (combines the trained models with soft voting)

## Data Flow
1. **Clinical Site Intake** – Clinical Data Gateway receives validated payloads and pushes messages into IBM MQ; synthetic Kafka producers stream vitals, labs, medications, and adverse events.
2. **Streaming Ingestion (Level 1)** – Kafka consumers persist raw events into MinIO Bronze storage.
3. **Processing (Level 2)** – Spark streaming and batch jobs cleanse, deduplicate, standardise, and publish Silver and Gold Parquet datasets.
4. **Feature Engineering (Level 3)** – PySpark pipelines generate temporal, clinical, and contextual features into MinIO (offline Parquet) and Redis (online hashes).
5. **ML Pipeline (Level 4)** – Training jobs load offline feature partitions, train the five configured models, log experiments to MLflow, and register `adverse-event-predictor`. Model Serving exposes `/v1/predict` with Redis-backed caching.
6. **Orchestration, Observability & Platform (Levels 5–7)** – Airflow schedules pipeline DAGs, Prometheus/Grafana/OpenSearch monitor metrics and logs, and `gitops-deployment/` provides Kubernetes, ArgoCD, Istio, and Argo Rollouts manifests.

## Getting Started

### Prerequisites
- Docker 24+
- Docker Compose v2
- Python 3.11+ (for local utilities and unit tests)
- `jq` and `curl` for API validation

### Environment Setup
```bash
# Create your local environment file from the template
cp .env.template .env

# Ensure the manager script is executable
chmod +x pipeline-manager.sh
```

### First Run
```bash
# Start core infrastructure (MinIO, Postgres, Redis, Kafka)
./pipeline-manager.sh --start --level 0

# Check status and summary output
./pipeline-manager.sh --summary --level 0

# Bring up the ML pipeline stack (Levels 0–4)
./pipeline-manager.sh --start --level 4
```

## Managing the Pipeline
`pipeline-manager.sh` is the orchestration entrypoint. It supports combined short flags, hierarchical level selection, debug commands, and feature-engineering/training utilities.

### Management Commands (Mutually Exclusive)
- `--start` – `docker compose up -d` for the selected level and dependencies
- `--stop` – `docker compose down -v` (volumes removed for the targeted levels)
- `--restart-rebuild` – Stop, rebuild images without cache, start again
- `--clean` – Full cleanup with interactive confirmation

### Information Commands (Composable: e.g., `-vhso`)
- `-v`/`--visualize` – High-level topology diagrams
- `-h`/`--health-check` – Aggregated health probes per level
- `-l`/`--logs` – Tail service logs
- `-o`/`--open` – Print service URLs
- `-s`/`--summary` – Counts and status per level
- `-d`/`--stats` – Show data statistics (Level 1+)
- `--debug-level N` – Run cascading debug checks (`0`–`6`)

### Level Selection
- `--level <0-6>` – Target level (includes all lower dependencies; `0`=Infrastructure, `1`=Data Ingestion, `2`=Data Processing, `3`=Feature Engineering, `4`=ML Pipeline, `5`=Orchestration, `6`=Observability)

### Level 3 Feature Store & Level 4 Training Utilities
- `--compare-stores [DATE]` – Offline vs online feature parity (`--level 3`)
- `--inspect-feature-volume [NAME]` – Volume introspection (`--level 3`)
- `--monitor-feature-pipeline [DATE]` – End-to-end pipeline monitor (`--level 3`)
- `--query-offline-features [DATE]` – Inspect Parquet partitions (`--level 3`)
- `--query-online-features [PATIENT]` – Fetch Redis feature payloads (`--level 3`)
- `--run-training` – Trigger an on-demand ML training job (`--level 4`)

### AI Assistant
- Start Level 0 and the AI Assistant with `./pipeline-manager.sh --start --level 9` after filling the Level 9 entries from `.env.template` in `.env`.
- Ingest clinical datasets and protocols with `./pipeline-manager.sh --rag-ingest --level 9`.
- Ask a question with `curl -fsS http://localhost:8010/ask -H 'Content-Type: application/json' -d '{"question":"How many lab results are available?"}'`.
- Open Langfuse at [http://localhost:3100](http://localhost:3100).
- LiteLLM listens at [http://localhost:4010](http://localhost:4010) and the authenticated Clinical RAG MCP endpoint listens at [http://localhost:8011/mcp](http://localhost:8011/mcp).

### Example Workflows
```bash
# Start infrastructure + ingestion
./pipeline-manager.sh --start --level 1

# Monitor Spark processing with health + logs
./pipeline-manager.sh --health-check --logs --level 2

# Run the ML pipeline with health, URLs, and on-demand training
./pipeline-manager.sh --start -h -o --level 4
./pipeline-manager.sh --run-training --level 4

# Compare offline vs online feature stores
./pipeline-manager.sh --compare-stores --level 3

# Run debug checks for Levels 0–4
./pipeline-manager.sh --debug-level 4 --level 4

# Full clean reset up through Level 6
./pipeline-manager.sh --clean --level 6
```

## Operational Dashboards
| Service | URL | Level | Notes |
| ------- | --- | ----- | ----- |
| MinIO Console | http://localhost:9001 | 0 | Credentials from `.env` / `.env.template` |
| Kafka UI | http://localhost:8090 | 0 | Inspect topics and consumers |
| Redis Insight | http://localhost:5540 | 0 | Online feature debugging |
| Clinical Data Gateway | http://localhost:8082 | 1 | Spring Boot ingestion API |
| Lab Results Processor | http://localhost:8083 | 1 | Spring Boot IBM MQ consumer |
| Spark Master | http://localhost:8080 | 2 | Cluster and job monitoring |
| Spark Worker | http://localhost:8081 | 2 | Worker status UI |
| Model Serving API | http://localhost:8000 | 4 | `/health`, `/ready`, `/v1/predict` |
| MLflow Tracking UI | http://localhost:5050 | 4 | Experiments and model registry |
| Airflow Webserver | http://localhost:8085 | 5 | DAGs and schedules (credentials in `.env` / compose init) |
| Monitoring Service | http://localhost:8001 | 6 | Prometheus `/metrics` for drift and quality |
| Prometheus | http://localhost:9090 | 6 | Metrics scraping and alert rules |
| Grafana | http://localhost:3000 | 6 | Platform and ML dashboards |
| OpenSearch Dashboards | http://localhost:5601 | 6 | Log search and analytics |

## Running Tests

### Python Unit Tests
Runs locally with `pytest` and `pyyaml` (no Docker stack required):
```bash
pytest tests/unit -v
```
`tests/unit/test_config_loader.py` verifies `${VAR}` environment expansion and `model_config.yaml` validation; `test_features.py`, `test_model.py`, and `test_preprocessing.py` are empty placeholder files.

### Python Integration Tests
```bash
pytest tests/integration -v
```
Placeholder files (`test_kafka_spark.py`, `test_mlflow_integration.py`, `test_pipeline.py`) intended for tests against the running Docker Compose stack.

### Python End-to-End Tests
```bash
pytest tests/e2e -v
```
Placeholder files (`test_serving_api.py`, `test_training_pipeline.py`) intended for end-to-end Level 0–4 pipeline and serving API tests.

### Airflow DAG & Java Service Tests
```bash
# Airflow DAG validation tests (requires apache-airflow in Python environment)
python -m unittest orchestration/airflow/tests/test_dags.py

# Spring Boot service tests (requires JDK + Maven)
(cd applications/clinical-data-gateway && mvn test)
(cd applications/lab-results-processor && mvn test)
```

For manual stack validation across Levels 0–4, see [`docs/testing/LEVEL0-4_TEST_GUIDE.md`](docs/testing/LEVEL0-4_TEST_GUIDE.md).

## Developer Toolkit
```
healthcare-services/
├── .env.template               # Environment variable template
├── docker-compose.yml          # Service definitions and profiles (Levels 0–6)
├── pipeline-manager.sh         # Level-based stack orchestration
├── discover_models.sh          # Helper to inspect MLflow models
├── requirements.txt            # Root Python requirements
├── applications/               # 9 microservices, training, and serving apps
├── archive/                    # Legacy scripts (manage-pipeline.sh, scripts-old)
├── config/                     # Service configuration files
├── docs/                       # Architecture, testing, troubleshooting, runbooks
├── gitops-deployment/          # Level 7 Kubernetes, ArgoCD, Istio, Argo Rollouts
├── monitoring/                 # Level 6 Prometheus, Grafana, OpenSearch configs
├── notebooks/                  # Exploratory notebooks
├── operations/                 # Data generators and operational helpers
├── orchestration/              # Level 5 Airflow DAGs and Kubeflow pipelines
├── scripts/                    # Modular level scripts used by pipeline-manager.sh
├── test-data/                  # Sample test payloads
└── tests/                      # Unit, integration, and e2e test directories
```

### Frequently Used Commands
```bash
# Build project-specific images
docker compose build

# Run CI-equivalent syntax/undefined-name lint check
ruff check --select E9,F63,F7,F82 applications/ tests/

# Run training job on demand
./pipeline-manager.sh --run-training --level 4
```

## Roadmap
- **Levels 0–7 (Done):** Infrastructure, Data Ingestion, Spark Processing, Feature Engineering, ML Pipeline, Airflow Orchestration, Observability, and Kubernetes/GitOps Platform Engineering.
- **Level 8 (Planned — Security Testing):** SAST/DAST automation, vulnerability scanning, and active penetration testing scenarios.

## Contributing
1. Fork the repository and branch off `main`.
2. Run `pytest tests/unit -v` and `ruff check --select E9,F63,F7,F82 applications/ tests/`.
3. Update relevant docs under `docs/` when behaviour or ports change.
4. Open a pull request with a concise description and verification steps.

The platform is designed with HIPAA-style practices (anonymised IDs, audit logging); synthetic data only. Please keep these standards in mind when contributing new features.
