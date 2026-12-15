# Verify the local pipeline

Run commands from the repository root with the [local configuration](../../README.md#run-locally) in place. Start each level as needed. The manager starts lower-level dependencies.

## Level 0: infrastructure

```bash
./pipeline-manager.sh --start --level 0
./pipeline-manager.sh -hs --level 0
curl -fsS http://localhost:9000/minio/health/live
docker compose exec redis redis-cli ping
```

Open MinIO Console and verify that the `clinical-mlops` and `mlflow-artifacts` buckets exist after `minio-setup` exits.

## Level 1: ingestion

```bash
./pipeline-manager.sh --start --level 1
docker compose exec kafka kafka-topics --bootstrap-server kafka:29092 --list
docker compose logs --tail 50 kafka-producer kafka-consumer
curl -fsS http://localhost:8082/actuator/health
curl -fsS http://localhost:8083/actuator/health
```

Compare Kafka topic activity with MinIO objects under `clinical-mlops/raw/`. See [the dashboard guide](../debug-ui/access-guide.md) for the object path and expected messages.

## Level 2: Spark

```bash
./pipeline-manager.sh --start --level 2
docker compose logs --tail 50 spark-streaming spark-batch
```

Check the master UI at http://localhost:8080 for a registered worker. In MinIO, look for Parquet files under `clinical-mlops/processed/` and streaming checkpoints under `clinical-mlops/checkpoints/`. Match the output dataset and partition to the input described in the [Spark guide](../../applications/spark-processor/README.md).

## Level 3: feature engineering

```bash
./pipeline-manager.sh --start --level 3
docker compose logs --tail 50 feature-engineering
./pipeline-manager.sh --query-offline-features --level 3
docker compose exec redis redis-cli --scan --pattern 'patient:*:features'
```

When the logs report `PIPELINE COMPLETE`, check the offline partition for the processed date and read a Redis hash with `HGETALL`. The [feature guide](../../applications/feature-engineering/README.md) lists the expected paths.

## Level 4: MLflow and model serving

Follow the [training and serving procedure](LEVEL4_MODEL_TRAINING_SERVING.md) to start tracking, register a model and verify an inference request.
