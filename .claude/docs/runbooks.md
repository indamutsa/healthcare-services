# Runbooks

## Local Compose

Work from the repository root. Use Bash 4 or later and Docker Compose v2. Create and configure `.env` from `.env.template` before first startup. Replace `N` below with the level. `--logs` follows output. Use `docker compose --profile '*' logs --tail 100 SERVICE` for a snapshot.

```bash
./pipeline-manager.sh --start --level N
./pipeline-manager.sh --health-check --level N
./pipeline-manager.sh --logs --level N
./pipeline-manager.sh --restart-rebuild --level N
```

To pause services and keep volumes, use the targeted stop commands below. The manager's `--stop` for Levels 0–6 can remove project volumes, and Levels 2, 4 and 5 cascade to their dependencies. Level 9's manager stop keeps volumes. Check the relevant level script before using `--restart-rebuild`. The Level 6 rebuild runs Compose down with volumes.

| Level | Start and stop | Health and logs |
| --- | --- | --- |
| 0 | Manager start. Pause the project with `docker compose stop` if no other levels need to remain running. | Manager health and logs. Inspect `minio`, `minio-setup`, `kafka`, `postgres-mlflow` or `redis` as needed. |
| 1 | Manager start. Pause only the ingestion profile with `docker compose --profile data-ingestion stop clinical-data-generator kafka-producer kafka-consumer clinical-data-gateway lab-results-processor clinical-mq`. | Manager health and logs. Gateway and processor have `/actuator/health` on 8082 and 8083. |
| 2 | Manager start. Pause with `docker compose --profile data-processing stop spark-streaming spark-batch spark-worker spark-master`. | Manager health and logs. Check Spark worker registration and inspect the streaming and batch logs separately. |
| 3 | Manager start. Pause with `docker compose --profile features stop feature-engineering`. | Manager health and logs. Inspect the offline partition and online patient features with the [feature commands](../../docs/manage-pipeline/LEVEL_BASED_MANAGEMENT_GUIDE.md). |
| 4 | Manager start. Pause with `docker compose --profile ml-pipeline stop ml-training model-serving mlflow-server`. | Manager health and logs. Check MLflow on 5050 and serving on 8000, including `/ready` after the model is loaded. |
| 5 | Manager start. Pause with `docker compose --profile orchestration stop airflow-scheduler airflow-webserver airflow-init`. | Manager health and logs. Inspect the scheduler logs and the webserver on 8085. |
| 6 | Manager start. Pause with `docker compose --profile observability stop prometheus grafana monitoring-service opensearch opensearch-dashboards data-prepper filebeat cadvisor node-exporter`. | Use `docker compose --profile observability ps` and service logs. Probe Prometheus at `http://localhost:9090/-/healthy` and the monitoring API at `http://localhost:8001/health`. The manager has no Level 6 health implementation. |
| 7 | Use the [GitOps guide](../../gitops-deployment/README.md) for Kind and deployment. The Kind teardown script deletes the local cluster. | Check `kubectl get pods -A`, Argo CD app status and `kubectl logs -n NAMESPACE POD`. Check each app's source path against the checkout. |
| 8 | Planned. | No dedicated runtime. |
| 9 | Manager start and `./pipeline-manager.sh --stop --level 9`. | Manager health and logs. API and MCP health are on ports 8010 and 8011 respectively. |

## Level 4 training

Prepare a dated offline feature partition and start Level 4. Run `./pipeline-manager.sh --run-training --level 4`. Check the run and registered model `adverse-event-predictor` in MLflow, then check serving readiness. See the [Level 4 verification procedure](../../docs/testing/LEVEL4_MODEL_TRAINING_SERVING.md) for feature preparation and a prediction request.

## Level 9 ingest and MCP

Start Level 9, then run `./pipeline-manager.sh --rag-ingest --level 9`. Check that the job loads trial tables, fetches protocols and indexes documents. For SQL questions that depend on the upstream pipeline, prepare the required Silver data before running ingest. Use `POST http://localhost:8010/ask` with JSON containing `question` and an optional `thread_id`.

The project MCP server uses Streamable HTTP at `http://localhost:8011/mcp`. Export `MCP_AUTH_TOKEN` in the client process environment and approve the project MCP configuration when prompted. The root `.mcp.json` supplies the bearer header from that variable. `curl --fail --silent --show-error http://localhost:8011/health` checks the database from the MCP service. See the [clinical RAG guide](../../applications/clinical-rag/README.md) for tool names and request examples.

## Common failures

| Symptom | Action |
| --- | --- |
| MinIO unavailable | Check `http://localhost:9000/minio/health/live`, then inspect `minio` and `minio-setup` logs. Resolve the service or initialization failure before retrying jobs. |
| Kafka messages or Bronze files missing | Verify topics and offsets, then inspect the producer and consumer logs. Use the [Kafka guide](../../docs/deployment/kafka.md). For REST submissions, check the gateway, IBM MQ and lab processor instead. |
| Spark or features produce no data | Check Spark job logs and the input partitions. Match the requested processing date and time zone to a Silver partition before rerunning features. |
| MLflow unhealthy or serving unready | Verify PostgreSQL with `docker compose exec postgres-mlflow pg_isready -U mlflow`. Use port 5050 on the host and 5000 inside the container. Check the registry name and model version or stage before retrying serving. |
| Airflow DAG missing | Run `docker compose exec airflow-scheduler airflow dags list-import-errors` and fix failing imports. Rebuild the image when changing dependencies. |
| MCP returns an auth error | Confirm the client inherited `MCP_AUTH_TOKEN` and the server received the same value. Use a native MCP client without a browser Origin header. |

See [common pipeline issues](../../docs/troubleshooting/common-issues.md) for more diagnostics.
