# Applications

Service directories under `applications/`:

| Service | Language | Purpose | Port (Host:Container) |
| ------- | -------- | ------- | --------------------- |
| `clinical-data-gateway` | Java (Spring Boot) | Receives clinical trial REST payloads, validates them, and routes messages to IBM MQ. | `8082:8080` |
| `feature-engineering` | Python (PySpark) | Generates temporal, clinical, and contextual features into MinIO (offline) and Redis (online) feature stores. | — |
| `kafka-consumer` | Python | Consumes clinical event topics from Kafka and writes batched raw records to MinIO bronze storage. | — |
| `kafka-producer` | Python | Simulates synthetic clinical trial events (vitals, labs, medications, adverse events) and publishes them to Kafka. | — |
| `lab-results-processor` | Java (Spring Boot) | Consumes lab result messages from the IBM MQ `CLINICAL.LAB.RESULTS` queue and processes them. | `8083:8081` |
| `ml-training` | Python | Loads offline features from MinIO, trains binary classification models for `adverse_event_24h`, and logs/registers them in MLflow. | — |
| `model-serving` | Python (FastAPI) | Serves `/v1/predict` inference requests from the MLflow model registry with Redis prediction caching. | `8000:8000` |
| `monitoring-service` | Python (FastAPI) | Exposes Prometheus metrics (`/metrics`) for model drift, data quality, latency, and cache hit tracking. | `8001:8000` |
| `spark-processor` | Python (PySpark) | Runs Spark streaming and batch ETL jobs transforming MinIO data across Bronze, Silver, and Gold layers. | — (runs on Spark `8080`/`8081`) |
