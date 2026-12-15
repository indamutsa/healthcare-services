# Architecture

## Data flow

```mermaid
flowchart LR
    Producer[Synthetic Kafka producer] --> Kafka
    Generator[Synthetic REST generator] --> Gateway[Clinical Data Gateway]
    Gateway --> MQ[IBM MQ]
    MQ --> Lab[Lab Results Processor]
    Kafka --> Consumer[Kafka consumer] --> Bronze[MinIO Bronze JSON]
    Kafka --> Stream[Spark streaming] --> Silver[MinIO Silver Parquet]
    Bronze --> Batch[Spark batch] --> Silver
    Silver --> Features[Feature engineering]
    Features --> Offline[MinIO offline features]
    Features --> Online[Redis online features]
    Offline --> Training --> Registry[MLflow]
    Registry --> Serving[Prediction API] --> Cache[Redis prediction cache]
    Silver --> Ingest[Clinical RAG ingest]
    Protocols --> Ingest --> Postgres[PostgreSQL and pgvector]
    Postgres --> Tools[Guarded SQL and document retrieval]
    Tools --> MCP[Clinical MCP]
    MCP --> Agent[LangGraph trial assistant]
    Agent --> LiteLLM
    Agent --> Langfuse
```

Airflow uses LocalExecutor and PostgreSQL. Prometheus scrapes metrics. Filebeat forwards container logs through Data Prepper to OpenSearch. Grafana displays metrics and OpenSearch Dashboards queries logs.

## Storage contracts

| Layer | Storage and contract |
| --- | --- |
| Bronze | `clinical-mlops/raw/<topic_with_underscores>/date=YYYY-MM-DD/hour=HH/` in MinIO, written as raw JSON by the Kafka consumer. |
| Silver | MinIO Parquet under `processed/patient_vitals_stream/`, `processed/adverse_events_stream/`, `processed/lab_results/date=YYYY-MM-DD/` and `processed/medications/date=YYYY-MM-DD/`. Preserve streaming state under `checkpoints/`. |
| Gold | Derived features under `clinical-mlops/features/offline/date=YYYY-MM-DD/`. The feature job publishes current patient features to Redis. |
| Registry and serving | MLflow tracking metadata in PostgreSQL and model artifacts in the MinIO bucket `mlflow-artifacts`. Redis also holds a separate serving prediction cache. |
| Trial assistant | PostgreSQL trial tables and pgvector index. A separate checkpoint database stores conversation state. |

## Level dependencies

Arrows point from a prerequisite to the level that uses it. The manager starts all preceding levels for Levels 1–6. Level 9 starts with Level 0 and can ingest Level 2 Silver data when available.

```mermaid
flowchart LR
    L0[0 Infrastructure] --> L1[1 Ingestion] --> L2[2 Processing] --> L3[3 Features] --> L4[4 ML] --> L5[5 Orchestration] --> L6[6 Observability]
    L0 --> L9[9 Trial assistant]
    L2 -. Silver input .-> L9
    L7[7 Kubernetes and GitOps]
    L8[8 Security testing planned]
```

Level 7 deploys through its own manifests and does not require the local Compose stack.

## Published Compose ports

Every host port is published on `127.0.0.1` only.

| Level | Service | Host port to container port |
| --- | --- | --- |
| 0 | MinIO API / console | 9000 / 9001 |
| 0 | Kafka / Kafka UI | 9092 / 8090 to 8080 for the UI |
| 0 | MLflow PostgreSQL / Airflow PostgreSQL | 5432 / 5433 to 5432 for Airflow |
| 0 | Redis / Redis Insight | 6379 / 5540 |
| 0 | Redis, PostgreSQL and Kafka exporters | 9121, 9187, 9188 to 9187 for Airflow PostgreSQL, 9308 |
| 1 | IBM MQ listener / console | 1414 / 9443 |
| 1 | Clinical Data Gateway / Lab Results Processor | 8082 to 8080 / 8083 to 8081 |
| 2 | Spark master UI, cluster and REST / worker UI | 8080, 7077, 6066 / 8081 |
| 4 | MLflow / prediction API | 5050 to 5000 / 8000 |
| 5 | Airflow webserver | 8085 to 8080 |
| 6 | Prometheus / Grafana / monitoring API | 9090 / 3000 / 8001 to 8000 |
| 6 | OpenSearch / OpenSearch Dashboards | 9200, 9600 / 5601 |
| 6 | Data Prepper / cAdvisor / Node Exporter | 2021, 21890 / 8086 to 8080 / 9100 |
| 9 | Clinical PostgreSQL / Langfuse | 5434 to 5432 / 3100 to 3000, loopback only |
| 9 | Clinical RAG API / LiteLLM / Clinical MCP | 8010 to 8000 / 4010 to 4000 / 8011 to 8000, loopback only |

Use the Compose service hostname and container port inside the network. The internal Kafka bootstrap listener is `kafka:29092`. See [Compose](../../docker-compose.yml) and the [system overview](../../docs/architecture/system-overview.md).
