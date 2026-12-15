# Applications

| Service | Purpose | Host:container port |
| --- | --- | --- |
| `clinical-data-gateway` | Spring Boot REST ingress and IBM MQ routing | `8082:8080` |
| `lab-results-processor` | Spring Boot consumer for clinical IBM MQ queues | `8083:8081` |
| `kafka-producer` | Synthetic Kafka events | |
| `kafka-consumer` | Batched raw Kafka events in MinIO | |
| [Spark processor](spark-processor/) | Streaming and batch conversion to Silver Parquet | |
| [Feature engineering](feature-engineering/) | PySpark features for MinIO and Redis | |
| `ml-training` | Binary classification for `adverse_event_24h`, tracked in MLflow | |
| [Model serving](../docs/testing/LEVEL4_MODEL_TRAINING_SERVING.md) | FastAPI predictions with a Redis prediction cache | `8000:8000` |
| `monitoring-service` | Prometheus metrics with simulated monitoring values | `8001:8000` |
| [Clinical RAG](clinical-rag/) | Trial question answering and MCP tools | `8010:8000` and `8011:8000` |
