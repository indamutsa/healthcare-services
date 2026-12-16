# Clinical Trials MLOps Platform

[![CI](https://github.com/indamutsa/healthcare-services/actions/workflows/ci.yml/badge.svg)](https://github.com/indamutsa/healthcare-services/actions/workflows/ci.yml)

A local MLOps stack for synthetic clinical trial data. It turns patient events into features, trains models to predict `adverse_event_24h`, and serves predictions through FastAPI. A separate service answers questions about trial records and protocols.

```mermaid
flowchart LR
    Gen[Synthetic generators] --> Kafka
    Gen --> GW[Clinical Data Gateway] --> MQ[IBM MQ] --> Lab[Lab Results Processor]
    Kafka --> Bronze[(MinIO Bronze)]
    Kafka --> Spark
    Bronze --> Spark[Spark] --> Silver[(MinIO Silver)]
    Silver --> Feat[Feature engineering]
    Feat --> Offline[(Offline features)]
    Feat --> Redis[(Redis online store)]
    Offline --> Train[Training] --> MLflow[(MLflow registry)] --> Serve[Model serving]
    Redis -.-> Serve
    Silver -.-> RAG[Clinical RAG]
```

| Level | Compose profile | Components |
| --- | --- | --- |
| 0 | Base services | MinIO, PostgreSQL, Redis, Kafka, Zookeeper, Kafka UI, Redis Insight |
| 1 | `data-ingestion` | Kafka producer and consumer, IBM MQ, Clinical Data Gateway, Lab Results Processor |
| 2 | `data-processing` | Spark cluster, streaming vitals and adverse events, batch labs and medications |
| 3 | `features` | PySpark features, MinIO offline store, Redis online store |
| 4 | `ml-pipeline` | MLflow tracking, on-demand training, FastAPI inference and Redis prediction caching |
| 5 | `orchestration` | Airflow webserver, scheduler and the daily feature DAG |
| 6 | `observability` | Prometheus, Grafana, OpenSearch, Data Prepper, Filebeat and monitoring service |
| 9 | `rag` | Clinical question answering, PostgreSQL with pgvector, LiteLLM, Langfuse and MCP |

[Level 7 Kubernetes manifests](gitops-deployment/) are managed separately from Compose. Level 8 security testing is planned. See the [architecture guide](docs/architecture/system-overview.md) for storage paths and the two ingestion routes, and [Status](#status) for what each part is.

## Run locally

Install Docker with Compose v2 and use Bash 4.2 or later. Run commands from the repository root. If `/bin/bash` is older, invoke the manager with a Bash 4.2+ binary. See the [pipeline manager guide](docs/manage-pipeline/README.md) for lifecycle commands.

Create `.env` from the template. The generator fills every empty secret with a random value and does not print them. Compose reads the whole file on every command, so each required variable must be non-empty even for services you do not start.

```bash
./scripts/common/generate-env.sh
./pipeline-manager.sh --start --level 1
./pipeline-manager.sh --summary --level 1
```

Level 1 builds the Java services with a pinned Maven image and runs IBM MQ from the official `icr.io/ibm-messaging/mq` image, with the queues defined in [config/ibm-mq](config/ibm-mq/20-clinical.mqsc). Nothing needs to be built by hand first.

Stopping and removing data are separate commands:

```bash
./pipeline-manager.sh --stop --level 1    # stops services, keeps all volumes and data
./pipeline-manager.sh --reset             # lists the project's containers and volumes, then asks you to type the project name before deleting them
```

Python dependencies live in each service directory (`applications/*/requirements.txt`, `orchestration/airflow/requirements.txt`, `orchestration/kubeflow/requirements.txt`); there is no root `requirements.txt`. The optional model-discovery helper for local tooling is [scripts/optional/discover_models.sh](scripts/optional/discover_models.sh) and is not part of the stack.

For model training, see [Evaluation](#evaluation) and the [Level 4 guide](docs/testing/LEVEL4_MODEL_TRAINING_SERVING.md). The [training configuration](applications/ml-training/configs/model_config.yaml) enables logistic regression, random forest and XGBoost. The neural network is off by default and the ensemble is not wired into training.

For the trial assistant, configure the Level 9 entries in `.env` (the generator also creates the service tokens; `ANTHROPIC_API_KEY` is yours to supply), then run:

```bash
./pipeline-manager.sh --start --level 9
./pipeline-manager.sh --rag-ingest --level 9

RAG_API_TOKEN=$(grep '^RAG_API_TOKEN=' .env | cut -d= -f2-)
curl -fsS http://127.0.0.1:8010/ask \
  -H "Authorization: Bearer ${RAG_API_TOKEN}" \
  -H 'Content-Type: application/json' \
  -d '{"question":"How many lab results are available?"}'
```

Level 9 starts base infrastructure. To query local trial data, populate the upstream Silver datasets before the ingest step. See the [clinical RAG guide](applications/clinical-rag/README.md) for configuration and MCP access.

### API keys

| Variable | Protects |
| --- | --- |
| `MODEL_API_KEY` | `POST /v1/predict` on model serving, sent as `X-API-Key` |
| `MODEL_ADMIN_API_KEY` | `POST /model/reload`, sent as `X-Admin-API-Key`; use a different value from `MODEL_API_KEY` |
| `RAG_API_TOKEN` | `POST /ask` on the clinical RAG API, sent as a bearer token |
| `MCP_AUTH_TOKEN` | The clinical RAG MCP server |

Compose requires `MODEL_API_KEY`, `MODEL_ADMIN_API_KEY` and `RAG_API_TOKEN`, and none has a default. The MCP server answers 401 to every call until `MCP_AUTH_TOKEN` is set. `./scripts/common/generate-env.sh` generates all four. Every host port in `docker-compose.yml` is published on `127.0.0.1` only.

## Local endpoints

| Service | Host URL |
| --- | --- |
| MinIO Console | http://localhost:9001 |
| Kafka UI | http://localhost:8090 |
| Redis Insight | http://localhost:5540 |
| Clinical Data Gateway | http://localhost:8082 |
| Lab Results Processor | http://localhost:8083/actuator/health |
| Spark master and worker | http://localhost:8080 and http://localhost:8081 |
| Model Serving API | http://localhost:8000/docs |
| MLflow | http://localhost:5050 |
| Airflow | http://localhost:8085 |
| Monitoring service | http://localhost:8001/metrics |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 |
| OpenSearch Dashboards | http://localhost:5601 |
| Clinical RAG API | http://localhost:8010/health |
| Clinical RAG MCP | http://localhost:8011/mcp |
| LiteLLM | http://localhost:4010 |
| Langfuse | http://localhost:3100 |

## Status

| Component | State | Notes |
| --- | --- | --- |
| Base services (MinIO, PostgreSQL, Redis, Kafka) | Implemented | Redis requires a password; Kafka is plaintext on the internal network and published on loopback only. |
| Kafka producer and consumer | Implemented | The consumer commits Kafka offsets only after the batch is written to MinIO. |
| REST route: Clinical Data Gateway, IBM MQ, Lab Results Processor | Implemented | Unit tests cover the Java services. The gateway has no client authentication; it is reachable on loopback only. |
| Spark streaming and batch jobs | Implemented | Streaming offsets and data-loss behavior are set with `KAFKA_STARTING_OFFSETS` and `KAFKA_FAIL_ON_DATA_LOSS`. |
| Feature engineering | Implemented | 24-hour forward label, point-in-time lab and medication joins, Redis online store. |
| Training and MLflow | Implemented | Time-based split with an embargo and registration gates. Neural network is off by default; the ensemble option is not wired. |
| Model serving | Implemented | Redis score cache, API keys, Prometheus metrics at `/metrics`. |
| Airflow DAG `feature_engineering_schedule` | Implemented | The only DAG that Airflow loads. It starts the feature job through `DOCKER_HOST`, which must point at a Docker API you choose to expose, for example a socket proxy. It is empty by default and the Docker socket is never mounted, so the job task fails until you set it. |
| Other Airflow DAGs, operators and sensors | Example | In `orchestration/airflow/examples/`. Their steps are simulated and Airflow does not load them. |
| Kubeflow pipelines | Example | A sketch in `orchestration/kubeflow/`. Component functions are placeholders and nothing runs or compiles them. |
| Prometheus, Grafana, OpenSearch, Data Prepper, Filebeat | Implemented | Prometheus scrapes model serving, the monitoring service and the infrastructure exporters. |
| Monitoring service | Implemented | Probes model serving and reports the result. It does not compute drift or data quality; `demo_*` series appear only with `DEMO_MODE=true`. |
| Clinical RAG and MCP server | Implemented | Read-only SQL role plus a SQL guard, bearer-token auth, golden evaluation set in `applications/clinical-rag/evals`. Needs a model provider key. |
| Level 7 route: Kustomize base and overlays, Argo CD Applications | Implemented | The one canonical route, in `gitops-deployment/kubernetes-manifests/`. CI renders every overlay. It has not been applied to a cluster in this repository. |
| Terraform, Istio, Argo Rollouts, Helm chart, LocalStack, scanner configs | Example | Reference material under `gitops-deployment/`. The Terraform sketch is not validated. |
| Level 8 security testing | Planned | No code yet. |
| CI | Implemented | Ruff, unit tests, Airflow DAG tests, shell checks, YAML parsing, Kustomize rendering, gitleaks and Maven tests. |

## Evaluation

**Task.** Binary classification of `adverse_event_24h`. A row at prediction time `t` is positive when the patient has an adverse event after `t` and no later than `t` plus 24 hours. Events at or before `t` never count. A row whose 24-hour follow-up is still open has no label and is excluded from training.

**Split.** Rows are ordered by timestamp and cut into train, validation and test in the ratios set in `data.split_ratios` (time-based, never shuffled). Rows within 24 hours before the start of the next split are dropped (`data.embargo_hours`), so no label looks into a later split. Training stops before fitting if any split is empty or has a single class, and prints the row and class counts.

**Metrics logged to MLflow.** For every trained model, each split's metrics are logged as `val_<name>` and `test_<name>`: `roc_auc`, `pr_auc`, `precision`, `sensitivity` (recall), `specificity`, `npv`, `f1_score`, `accuracy`, the confusion counts (`tp`, `tn`, `fp`, `fn`), and `precision_at_target_recall`. Threshold-based values use `evaluation.default_threshold`. Curves and plots are stored as run artifacts.

**Registration gates.** Checked on the validation split. A model is registered as `adverse-event-predictor` only if both pass; the passing model with the highest validation ROC AUC wins. If none passes, the run fails and nothing is registered. The configured values in `model_config.yaml` are:

| Gate | Setting | Configured value |
| --- | --- | --- |
| Minimum ROC AUC | `evaluation.min_auc` | 0.70 |
| Minimum precision at the target recall | `evaluation.min_precision_at_80_recall` | 0.30 |
| Target recall for that precision | `evaluation.target_recall` | 0.80 |

**Reproduce a run.** The data is synthetic and generated on your machine, so run the pipeline first.

```bash
./pipeline-manager.sh --start --level 3
./pipeline-manager.sh --query-offline-features --level 3   # explores the offline Parquet partitions that exist
```

Add the first and last partition dates to train on to `.env`, then train:

```bash
# in .env
TRAIN_START_DATE=<first date=YYYY-MM-DD partition>
TRAIN_END_DATE=<last date=YYYY-MM-DD partition>
```

```bash
./pipeline-manager.sh --run-training --level 4
```

Rows are labelled only after their 24-hour follow-up has passed, so let the generator run for more than a day or run the feature job for earlier dates (`PROCESS_DATE`). Training stops with an explicit message if the dates are missing or a split lacks a class.

Open MLflow at http://localhost:5050. The runs are in the `clinical_adverse_events` experiment: a parent run named `training_pipeline_<timestamp>` with one child run per model, each holding the `val_*` and `test_*` metrics above. The registered model is under Models as `adverse-event-predictor`. To serve it, move the chosen version to the `Production` stage and follow the [Level 4 guide](docs/testing/LEVEL4_MODEL_TRAINING_SERVING.md).

No benchmark numbers are published here. Results depend on the synthetic data generated locally, so they change with every run and say nothing about real patients.

## Security

- All records are synthetic. Do not load real patient data into this stack.
- Secrets are never committed. Compose reads them from `.env`, which Git ignores; `.env.template` lists the names only. In Kubernetes, staging and production read them through ExternalSecrets, and development uses `kubectl create secret` from local files that Git ignores. CI runs gitleaks.
- Every host port is bound to `127.0.0.1`. Redis requires a password.
- Model serving, the clinical RAG API and the MCP server require keys or tokens (see [API keys](#api-keys)). The clinical RAG service runs generated SQL as a read-only PostgreSQL role after a SQL guard validates it. The Clinical Data Gateway has no client authentication.
- To report a security issue, open a private security advisory: <https://github.com/indamutsa/healthcare-services/security/advisories/new>. Do not post details in a public issue.

## Development

[Applications](applications/) lists the service directories. [Orchestration](orchestration/) covers Airflow and Kubeflow pipeline definitions. The [documentation index](docs/) links API references, operational guides and troubleshooting.

CI runs the checks below. Install `pytest`, `pandas`, `numpy`, `pyyaml`, `sqlglot` and `ruff` for the first two. The Airflow tests need `apache-airflow==2.7.3` and `orchestration/airflow/requirements.txt`. Java service tests need JDK 17 and Maven.

```bash
pytest tests/unit -v
ruff check --select E9,F63,F7,F82 applications/ orchestration/ tests/
REQUIRE_AIRFLOW=1 pytest orchestration/airflow/tests
(cd applications/clinical-data-gateway && mvn -B -q test)
(cd applications/lab-results-processor && mvn -B -q test)
```

See the [Levels 0–4 verification guide](docs/testing/LEVEL0-4_TEST_GUIDE.md) for checks that use the local stack. Use synthetic data for new test inputs and logs. Update the relevant documentation when service behaviour or ports change.
