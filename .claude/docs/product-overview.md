# Product overview

Clinical trial events arrive through separate messaging routes. The platform turns synthetic events into validated datasets and features, trains a binary classifier for `adverse_event_24h`, and serves predictions through an API. A separate service answers trial questions from protocol excerpts and structured records.

## Users

| User | Task |
| --- | --- |
| Trial operations | Follow a synthetic submission through ingestion and check that downstream data arrives. |
| Data scientists | Compare feature partitions, train on historical data, and track model versions in MLflow. |
| Safety reviewers | Examine synthetic adverse-event predictions and check the sources or SQL behind trial answers. |

## Delivery by level

| Level | Status | What it delivers |
| --- | --- | --- |
| 0 | Implemented | MinIO object storage, PostgreSQL service databases, Redis and Kafka with ZooKeeper. |
| 1 | Implemented | Synthetic Kafka events persisted as Bronze JSON, plus a separate REST-to-IBM MQ gateway and consumer. |
| 2 | Implemented | Spark Silver Parquet. Streaming processes vitals and adverse events from Kafka. Batch processes labs and medications from Bronze. |
| 3 | Implemented | Dated offline features in MinIO and current patient features in Redis. |
| 4 | Implemented | On-demand training, MLflow run tracking and registration, and the FastAPI prediction service. |
| 5 | Implemented | Airflow scheduler and webserver with one scheduled DAG, `feature_engineering_schedule`. Other DAGs in `orchestration/airflow/examples/` are simulated and not loaded. |
| 6 | Implemented | Prometheus metrics, Grafana dashboards, container logs in OpenSearch and a monitoring API. |
| 7 | Implemented | Kustomize base and overlays and Argo CD applications in `gitops-deployment/`, rendered by CI and not applied to a cluster in this repository. Terraform, Istio and rollout resources are examples. |
| 8 | Planned | Dedicated security testing. |
| 9 | Implemented | Trial question answering over PostgreSQL and pgvector through `/ask` or MCP. |

## Non-goals

- Handling real patient data, making clinical decisions, or certifying regulatory compliance.
- Reporting clinical model validity or predictive performance beyond the synthetic evaluation.
- Running Kubernetes or Level 8 tooling through the local Compose manager.
