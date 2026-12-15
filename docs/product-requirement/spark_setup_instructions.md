# Spark processor setup

Use the [Spark processor README](../../applications/spark-processor/README.md) to start the cluster and check streaming and batch outputs. The service definitions are in [docker-compose.yml](../../docker-compose.yml). On the Compose network, Spark uses `spark://spark-master:7077`, Kafka uses `kafka:29092`, and the jobs access MinIO at `http://minio:9000`.

To change the lab and medication lookback for a manual batch execution, pass `PROCESS_HOURS` to the job container. The entrypoint repeats the job after the configured interval, so use the Spark processor README to check output and stop the manual run when finished.
