# Clinical Trials MLOps Platform

[![CI](https://github.com/indamutsa/healthcare-services/actions/workflows/ci.yml/badge.svg)](https://github.com/indamutsa/healthcare-services/actions/workflows/ci.yml)

A local MLOps stack for synthetic clinical trial data. It turns patient events into features, trains models to predict `adverse_event_24h`, and serves predictions through FastAPI. A separate service answers questions about trial records and protocols.

| Level | Compose profile | Components |
| --- | --- | --- |
| 0 | Base services | MinIO, PostgreSQL, Redis, Kafka, Zookeeper, Kafka UI, Redis Insight |
| 1 | `data-ingestion` | Kafka producer and consumer, IBM MQ, Clinical Data Gateway, Lab Results Processor |
| 2 | `data-processing` | Spark cluster, streaming vitals and adverse events, batch labs and medications |
| 3 | `features` | PySpark features, MinIO offline store, Redis online store |
| 4 | `ml-pipeline` | MLflow tracking, on-demand training, FastAPI inference and Redis prediction caching |
| 5 | `orchestration` | Airflow webserver, scheduler and example DAGs |
| 6 | `observability` | Prometheus, Grafana, OpenSearch, Data Prepper, Filebeat and monitoring service |
| 9 | `rag` | Clinical question answering, PostgreSQL with pgvector, LiteLLM, Langfuse and MCP |

[Level 7 Kubernetes manifests](gitops-deployment/) are managed separately from Compose. Level 8 security testing is planned. See the [architecture guide](docs/architecture/system-overview.md) for storage paths and the two ingestion routes.

## Run locally

Install Docker with Compose v2 and use Bash 4.2 or later. Run commands from the repository root. If `/bin/bash` is older, invoke the manager with a Bash 4.2+ binary. See the [pipeline manager guide](docs/manage-pipeline/README.md) for lifecycle commands and volume handling.

```bash
cp .env.template .env
./pipeline-manager.sh --start --level 1
./pipeline-manager.sh --summary --level 1
```

For model training, use the [Level 4 guide](docs/testing/LEVEL4_MODEL_TRAINING_SERVING.md) to prepare offline features, train a model and check the API. The [training configuration](applications/ml-training/configs/model_config.yaml) defines logistic regression, random forest, XGBoost, a PyTorch neural network and a soft-voting ensemble.

For the trial assistant, configure the Level 9 entries in `.env`, then run:

```bash
./pipeline-manager.sh --start --level 9
./pipeline-manager.sh --rag-ingest --level 9

curl -fsS http://localhost:8010/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"How many lab results are available?"}'
```

Level 9 starts base infrastructure. To query local trial data, populate the upstream Silver datasets before the ingest step. See the [clinical RAG guide](applications/clinical-rag/README.md) for configuration and MCP access.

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

## Development

[Applications](applications/) lists the service directories. [Orchestration](orchestration/) covers Airflow and Kubeflow pipeline definitions. The [documentation index](docs/) links API references, operational guides and troubleshooting.

Run Python unit tests and the CI lint selection with `pytest`, `pyyaml` and `ruff` installed. The Airflow tests require Apache Airflow. Java service tests require a JDK and Maven.

```bash
pytest tests/unit -v
ruff check --select E9,F63,F7,F82 applications/ tests/
python -m unittest orchestration/airflow/tests/test_dags.py
(cd applications/clinical-data-gateway && mvn test)
(cd applications/lab-results-processor && mvn test)
```

See the [Levels 0–4 verification guide](docs/testing/LEVEL0-4_TEST_GUIDE.md) for checks that use the local stack. Use synthetic data for new test inputs and logs. Update the relevant documentation when service behaviour or ports change.
