# Project map

## Repository folders

| Path | Purpose |
| --- | --- |
| `.claude/` | Project handbook, agents, commands, hooks and local developer checks. |
| `.devcontainer/` | Development container configuration. |
| `.github/` | The active CI workflow. Archived workflows are in `docs/archive/workflows/`. |
| `applications/` | Application images and jobs, listed below. |
| `config/` | Environment files, the IBM MQ queue definitions (`ibm-mq/20-clinical.mqsc`) and settings for LiteLLM, MLflow, monitoring and security. |
| `db/` | Level 9 PostgreSQL image and initialization scripts. |
| `docs/` | Architecture, APIs, deployment, testing and troubleshooting, plus `archive/` for inactive workflows. |
| `gitops-deployment/` | Level 7 Kustomize base and overlays, Argo CD, kind and Terraform, plus `examples/` and `archive/` for material outside the main route. |
| `monitoring/` | Prometheus, Grafana, OpenSearch, Data Prepper and Filebeat configuration, `examples/` and a monitoring health script. |
| `operations/` | Data generator image and scripts, DVC files and Jenkins pipeline files. |
| `orchestration/` | One Airflow DAG with its tests, simulated example DAGs in `airflow/examples/`, and a Kubeflow pipeline sketch. |
| `scripts/` | Level lifecycle, health and diagnostics used by `pipeline-manager.sh`; `common/generate-env.sh` creates `.env`; `optional/` holds developer tooling. |
| `test-data/` | Synthetic clinical samples, lab and ML scenarios, load-test inputs and protocol staging. |
| `tests/` | Python unit tests run by CI, grouped as `data`, `ml`, `orchestration`, `rag` and `serving`. |

## Applications

Entry paths are relative to the application directory. Ports are the local Compose host mappings.

| Application | Purpose | Language | Entry file | Host port | Level |
| --- | --- | --- | --- | --- | --- |
| `clinical-data-gateway` | Validates REST submissions and routes them to IBM MQ. | Java 17 | `src/main/java/com/healthcare/clinical_data_gateway/ClinicalDataGatewayApplication.java` | 8082 | 1 |
| `lab-results-processor` | Consumes clinical events from MQ queues. | Java 17 | `src/main/java/com/healthcare/lab_results_processor/LabResultsProcessorApplication.java` | 8083 | 1 |
| `kafka-producer` | Publishes synthetic clinical events. | Python | `producer.py` | None | 1 |
| `kafka-consumer` | Batches Kafka events into Bronze objects. | Python | `consumer.py` | None | 1 |
| `spark-processor` | Runs streaming and batch transformations. | PySpark | `jobs/bronze_to_silver_streaming.py`, `jobs/bronze_to_silver_batch.py` | Jobs have no host port. Cluster UI on 8080/8081. | 2 |
| `feature-engineering` | Generates offline and online features. | PySpark | `pipeline.py` | None | 3 |
| `ml-training` | Trains, evaluates and registers the model. | Python | `train.py` | None | 4 |
| `model-serving` | Loads the registered model, serves predictions and exposes `/metrics`. | Python | `api.py` | 8000 | 4 |
| `monitoring-service` | Probes model serving and exports the result; `demo_*` series only with `DEMO_MODE=true`. | Python | `main.py` | 8001 | 6 |
| `clinical-rag` | Answers trial questions, ingests records and protocols, and serves MCP tools. | Python | `app/api.py`, `ingest/run.py`, `app/mcp_server.py` | 8010 API, 8011 MCP | 9 |

The Level 1 REST generator lives under `operations/docker/clinical-data-generator/`. Its Docker image starts `entrypoint.sh`.
