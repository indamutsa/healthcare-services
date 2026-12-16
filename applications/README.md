# Applications

| Service | Purpose | Host:container port |
| --- | --- | --- |
| `clinical-data-gateway` | Spring Boot REST ingress and IBM MQ routing | `8082:8080` |
| `lab-results-processor` | Spring Boot consumer for clinical IBM MQ queues | `8083:8081` |
| `kafka-producer` | Synthetic Kafka events | |
| `kafka-consumer` | Batched raw Kafka events in MinIO | |
| [Spark processor](spark-processor/) | Streaming and batch conversion to Silver Parquet | |
| [Feature engineering](feature-engineering/) | PySpark features for MinIO and Redis | |
| `ml-training` | Time-split binary classification for `adverse_event_24h`, tracked in MLflow; registers a model only if it passes the configured gates ([evaluation](../README.md#evaluation)) | |
| [Model serving](model-serving/) | FastAPI predictions with a Redis score cache and Prometheus metrics at `/metrics` ([verification steps](../docs/testing/LEVEL4_MODEL_TRAINING_SERVING.md)) | `8000:8000` |
| `monitoring-service` | Probes model serving and exports probe results; fixed `demo_*` example series only when `DEMO_MODE=true` | `8001:8000` |
| [Clinical RAG](clinical-rag/) | Trial question answering and MCP tools | `8010:8000` and `8011:8000` |

Host ports bind to `127.0.0.1` only. Ports are listed in the [root README](../README.md#local-endpoints).
