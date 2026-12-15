# Pipeline component interfaces

The [system architecture](../architecture/system-overview.md) describes the running components. These are the data contracts that connect them.

| Producer | Interface | Consumer |
| --- | --- | --- |
| Kafka producer | JSON records on the configured Kafka topics | Kafka consumer and Spark streaming |
| Kafka consumer | UTC date- and hour-partitioned raw MinIO objects | Spark batch jobs |
| Spark | Parquet under the MinIO `processed/` prefix | Feature engineering and clinical RAG ingestion |
| Feature engineering | Dated Parquet and Redis patient feature hashes | Training and applications that query patient features |
| ML training | MLflow runs, artifacts and a model registry version | Model-serving API |
| Clinical Data Gateway | Validated IBM MQ messages with queue routing | Lab Results Processor |

When editing a contract, check the writer and reader together. In particular, Kafka topic names use hyphens where the raw object paths use underscores. Training reads offline features; the prediction API accepts a feature map and uses Redis for prediction caching.
