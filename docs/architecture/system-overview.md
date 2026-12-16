# System architecture

[Docker Compose](../../docker-compose.yml) defines the local services, port mappings and volumes. The [pipeline manager](../manage-pipeline/README.md) selects services by level. The [root README](../../README.md#local-endpoints) lists web endpoints exposed to the host.

## Ingestion

The Kafka producer publishes synthetic events to four topics: `patient-vitals`, `lab-results`, `medications` and `adverse-events`. The Kafka consumer writes batches of raw JSON to the `clinical-mlops` MinIO bucket. Inside the Compose network, applications use Kafka at `kafka:29092` and MinIO at `http://minio:9000`. Host clients use `localhost:9092` and `http://localhost:9000`.

The Clinical Data Gateway accepts REST payloads and routes validated events to IBM MQ. The Lab Results Processor listens to the MQ queues. The synthetic REST generator and the Kafka producer are separate inputs. See the [gateway API](../api/clinical-gateway-api.md) and [Kafka inspection commands](../deployment/kafka.md).

## Storage and processing

| Stage | Path within `clinical-mlops` | Writer |
| --- | --- | --- |
| Raw JSON (Bronze) | `raw/<topic_with_underscores>/date=YYYY-MM-DD/hour=HH/` | Kafka consumer |
| Processed streaming Parquet (Silver) | `processed/patient_vitals_stream/`, `processed/adverse_events_stream/` | Spark Structured Streaming, directly from Kafka |
| Processed batch Parquet (Silver) | `processed/lab_results/date=YYYY-MM-DD/`, `processed/medications/date=YYYY-MM-DD/` | Spark batch job, from Bronze |
| Streaming checkpoints | `checkpoints/` | Spark Structured Streaming |
| Offline features | `features/offline/date=YYYY-MM-DD/` | Feature engineering |

[Feature engineering](../../applications/feature-engineering/README.md) reads the Silver datasets. It writes dated Parquet features to MinIO and current patient features to Redis. It uses future adverse events to label offline training rows with `adverse_event_24h`.

## Model training and serving

The training job reads offline features and evaluates binary classifiers using the configured splits and metrics. It logs runs and artifacts to MLflow and attempts to register the best model as `adverse-event-predictor`. MLflow uses PostgreSQL for tracking metadata and MinIO for artifacts.

Model serving loads the registered model from MLflow. The client supplies feature values to `POST /v1/predict`. The API uses Redis to cache predictions. The online feature store and the prediction cache serve different purposes. See [training and API verification](../testing/LEVEL4_MODEL_TRAINING_SERVING.md).

## Orchestration and observability

The local Airflow webserver and scheduler use PostgreSQL and LocalExecutor. Airflow loads one DAG, `feature_engineering_schedule`, which runs the feature job for each date. Example DAGs with simulated steps and the Kubeflow pipeline sketch live outside the loaded DAG folder. See the [orchestration guide](../../orchestration/README.md) for the DAG inventory and the boundary between examples and runnable application jobs.

Prometheus collects service metrics, Grafana displays them, and Filebeat collects container logs. The monitoring service probes model serving and reports availability; it does not compute drift or data quality. The Data Prepper log pipeline writes to OpenSearch. Explore the resulting `logs-*` indices in OpenSearch Dashboards. See the [debug guide](../troubleshooting/debug-system.md).

## Trial question answering

The Level 9 ingest job loads structured trial data into PostgreSQL and indexes trial protocol text and visit records with pgvector. The service routes questions to validated read-only SQL, document retrieval or both. Clients use the `/ask` API or an MCP endpoint. LiteLLM routes model calls and Langfuse records traces and evaluation scores. See the [clinical RAG guide](../../applications/clinical-rag/README.md).

## Kubernetes

[GitOps manifests](../../gitops-deployment/) define Kubernetes resources, Kustomize overlays, Argo CD applications, Istio configuration and rollout resources. The Compose profiles and local host ports in this document apply to the local stack.
