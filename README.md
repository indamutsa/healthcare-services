# Clinical Trials MLOps Platform

[![CI](https://github.com/indamutsa/healthcare-services/actions/workflows/ci.yml/badge.svg)](https://github.com/indamutsa/healthcare-services/actions/workflows/ci.yml)

An end-to-end MLOps platform for clinical trial data. It ingests patient events from trial sites, processes them into a layered data lake, builds patient features, trains and serves a model that predicts adverse events, and provides an assistant that answers questions about the trial data and protocols.

The model predicts `adverse_event_24h`: whether a patient will have an adverse event within the next 24 hours. All data is synthetic. The design follows HIPAA-style practices such as anonymised patient IDs and audit logging.

The platform is split into levels. Each level is a Docker Compose profile that depends on the levels below it, and `pipeline-manager.sh` starts, checks and stops them.

| Capability | Level | Main components |
| ---------- | ----- | --------------- |
| Ingest patient events | 1 | Clinical Data Gateway, IBM MQ, Kafka |
| Clean and store data | 2 | Spark, MinIO (Bronze, Silver, Gold) |
| Build patient features | 3 | PySpark, MinIO offline store, Redis online store |
| Train and serve the model | 4 | MLflow, FastAPI model serving |
| Schedule jobs | 5 | Airflow |
| Monitor the platform | 6 | Prometheus, Grafana, OpenSearch |
| Deploy to Kubernetes | 7 | ArgoCD, Istio, Argo Rollouts |
| Answer questions about trials | 9 | LangGraph agent, pgvector, LiteLLM, Langfuse, MCP |

**Status:** Levels 0–7 and 9 are implemented; Level 8 (security testing) is planned. The full architecture is described in [`docs/architecture/system-overview.md`](docs/architecture/system-overview.md).

## Table of Contents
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
| 9 | AI Assistant | Clinical RAG + text-to-SQL agent (LangGraph), pgvector, LiteLLM, Langfuse, MCP server | `rag` | Done |

## Models
Configured in [`applications/ml-training/configs/model_config.yaml`](applications/ml-training/configs/model_config.yaml) for binary classification on `adverse_event_24h` (registered in MLflow as `adverse-event-predictor`):
- **Logistic Regression** (baseline, L2-regularised, balanced class weights)
- **Random Forest** (100 trees, max depth 10, balanced class weights)
- **XGBoost** (primary model, `binary:logistic`, AUC evaluation with early stopping)
- **Neural Network** (PyTorch MLP: `[256, 128, 64]` hidden layers, ReLU, dropout 0.3, sigmoid output)
- **Soft-Voting Ensemble** (combines the trained models with soft voting)

## Data Flow

```mermaid
flowchart LR
    subgraph L1["Level 1 · Ingestion"]
        SITE[Trial sites] --> GW[Clinical Data Gateway] --> MQ[IBM MQ]
        PROD[Kafka producers] --> K[Kafka]
        MQ --> K
    end
    K --> BRONZE[(MinIO Bronze<br/>raw events)]
    subgraph L2["Level 2 · Processing"]
        BRONZE --> SPARK[Spark streaming + batch] --> SILVER[(Silver / Gold<br/>Parquet)]
    end
    subgraph L3["Level 3 · Features"]
        SILVER --> FE[Feature engineering]
        FE --> OFF[(Offline store<br/>MinIO)]
        FE --> ON[(Online store<br/>Redis)]
    end
    subgraph L4["Level 4 · ML"]
        OFF --> TRAIN[Training] --> MLF[MLflow registry]
        MLF --> SERVE[Model serving<br/>/v1/predict]
        ON --> SERVE
    end
    subgraph L9["Level 9 · AI Assistant"]
        SILVER --> ING[Ingest]
        PDF[Trial protocol PDFs<br/>ClinicalTrials.gov] --> ING
        ING --> PG[(Postgres + pgvector<br/>trial tables + doc chunks)]
        PG --> AGENT[LangGraph agent<br/>SQL + RAG] --> ASK["/ask API · MCP server"]
        AGENT --> LLM[LiteLLM → Claude]
    end
    AF[Airflow · Level 5] -. schedules .-> SPARK & FE & TRAIN
    OBS[Prometheus · Grafana · OpenSearch · Langfuse<br/>Levels 6 + 9] -. watches .-> SERVE & AGENT
```

| Step | Level | What happens |
| ---- | ----- | ------------ |
| Intake | 1 | The Clinical Data Gateway validates site payloads and publishes them to IBM MQ. Kafka producers stream vitals, lab results, medications and adverse events. |
| Raw storage | 1 | Kafka consumers write raw events unchanged to the MinIO Bronze layer. |
| Processing | 2 | Spark streaming and batch jobs clean, deduplicate and standardise the events into Silver and Gold Parquet datasets. |
| Features | 3 | PySpark jobs compute temporal and clinical features per patient and write them to MinIO (for training) and Redis (for low-latency serving). |
| Training and serving | 4 | Training jobs read the offline features, train the configured models, log runs to MLflow and register `adverse-event-predictor`. The serving API answers `/v1/predict` using the registered model and Redis features. |
| Operations | 5–7 | Airflow schedules the processing, feature and training jobs. Prometheus, Grafana and OpenSearch collect metrics and logs. `gitops-deployment/` holds the Kubernetes, ArgoCD, Istio and Argo Rollouts manifests. |
| Assistant | 9 | An ingest job copies the Silver tables into Postgres and converts public trial protocol PDFs into searchable text chunks in pgvector. For each question, a LangGraph agent queries the tables with read-only SQL, searches the protocols, or does both, and returns an answer with its sources. Model calls go through LiteLLM, runs are traced and scored in Langfuse, and the same tools are available to external clients through an MCP server. |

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
- `--level <0-6|9>` – Target level, including its dependencies: `0` Infrastructure, `1` Data Ingestion, `2` Data Processing, `3` Feature Engineering, `4` ML Pipeline, `5` Orchestration, `6` Observability, `9` AI Assistant

### Level 3 Feature Store & Level 4 Training Utilities
- `--compare-stores [DATE]` – Offline vs online feature parity (`--level 3`)
- `--inspect-feature-volume [NAME]` – Volume introspection (`--level 3`)
- `--monitor-feature-pipeline [DATE]` – End-to-end pipeline monitor (`--level 3`)
- `--query-offline-features [DATE]` – Inspect Parquet partitions (`--level 3`)
- `--query-online-features [PATIENT]` – Fetch Redis feature payloads (`--level 3`)
- `--run-training` – Trigger an on-demand ML training job (`--level 4`)

### AI Assistant (Level 9)
Fill in the Level 9 entries of `.env` (see `.env.template`), then:
```bash
./pipeline-manager.sh --start --level 9
./pipeline-manager.sh --rag-ingest --level 9

curl -fsS http://localhost:8010/ask \
  -H 'Content-Type: application/json' \
  -d '{"question": "How many lab results are available?"}'
```
See [`applications/clinical-rag/README.md`](applications/clinical-rag/README.md) for the agent design and MCP usage.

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
| Clinical RAG API | http://localhost:8010 | 9 | `/ask`, `/health`, `/metrics` |
| Clinical RAG MCP | http://localhost:8011/mcp | 9 | MCP endpoint, bearer token required |
| LiteLLM Gateway | http://localhost:4010 | 9 | Model routing, fallback and spend limits |
| Langfuse | http://localhost:3100 | 9 | Agent traces and evaluation scores |

## Running Tests

### Python Unit Tests
Run without the Docker stack (requires `pytest` and `pyyaml`):
```bash
pytest tests/unit -v
```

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
├── docker-compose.yml          # Service definitions and profiles (Levels 0–6, 9)
├── pipeline-manager.sh         # Level-based stack orchestration
├── discover_models.sh          # Helper to inspect MLflow models
├── requirements.txt            # Root Python requirements
├── applications/               # Services, training, serving and the clinical assistant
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
└── tests/                      # Python unit tests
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
Level 8 (security testing) is next: SAST and DAST automation, vulnerability scanning and penetration testing scenarios.

## Contributing
1. Fork the repository and branch off `main`.
2. Run `pytest tests/unit -v` and `ruff check --select E9,F63,F7,F82 applications/ tests/`.
3. Update relevant docs under `docs/` when behaviour or ports change.
4. Open a pull request with a concise description and verification steps.

Use synthetic data only, and keep patient identifiers anonymised in any new data or logs.
