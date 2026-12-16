# Common pipeline issues

Start with `docker compose ps -a` and the [diagnostic levels](debug-system.md). Use the service name from Compose when requesting logs.

| Symptom | Check |
| --- | --- |
| MinIO is unreachable | Call `http://localhost:9000/minio/health/live`, then inspect `minio` and `minio-setup` logs. |
| MLflow cannot reach PostgreSQL | Run `docker compose exec postgres-mlflow pg_isready -U mlflow`. |
| Redis queries fail | Run `docker compose exec redis redis-cli ping`. |
| Kafka topics or raw files are missing | Check the broker, producer and consumer using the [Kafka guide](../deployment/kafka.md). |
| The gateway receives requests but nothing is consumed | Inspect `clinical-data-gateway`, `clinical-mq` and `lab-results-processor` logs. Verify the [gateway](../api/clinical-gateway-api.md) and [consumer](../api/lab-processor-api.md) health endpoints. |
| Spark produces no files | Check the Spark master UI, the job logs and the raw data partition. See the [Spark guide](../../applications/spark-processor/README.md). |
| The feature job finds no source data | Compare the processing date with the Silver partition and the configured timezone. Use the [feature pipeline commands](../manage-pipeline/LEVEL_BASED_MANAGEMENT_GUIDE.md). |
| MLflow stays unhealthy | Test host port `5050` and container port `5000` using [the MLflow guide](../deployment/mlflow_setup.md). |
| Serving fails to load a model | Check the name, version and stage in the [registry and serving procedure](../testing/LEVEL4_MODEL_TRAINING_SERVING.md). |
| Airflow is missing a DAG | Check `airflow dags list-import-errors` and rebuild the image after editing DAGs. See [Airflow setup](../deployment/airflow_setup.md). |
| Docker runs out of memory or disk | Use `docker compose stats --no-stream` and `docker system df` to identify resource usage. |

For a disposable environment, see the [manager's `--stop`, `--clean` and `--reset` rules](../manage-pipeline/README.md) before resetting services. Volumes contain stored data, models and service state.
