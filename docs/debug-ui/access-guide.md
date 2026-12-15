# Inspect Kafka and MinIO data

The [local endpoint table](../../README.md#local-endpoints) lists service URLs. Use the Kafka and MinIO UIs to verify ingestion from the producer through raw storage.

1. Start Level 1 with `./pipeline-manager.sh --start --level 1`.
2. Open Kafka UI at http://localhost:8090. Check that the four [clinical topics](../deployment/kafka.md) exist. Inspect records and the `clinical-consumer-group` offsets.
3. Open MinIO Console at http://localhost:9001. Sign in with `MINIO_ACCESS_KEY` and `MINIO_SECRET_KEY` from your `.env` file. Browse `clinical-mlops/raw/patient_vitals/` and open the current UTC date and hour partition.
4. If there are Kafka records but no batch objects, check the consumer logs. Batches flush by count or elapsed time.

```bash
docker compose logs --tail 50 kafka-producer kafka-consumer
```

Look for `[OK] Sent to` in the producer logs and `[OK] Wrote batch to s3://` in the consumer logs. Use [Compose inspection](inspect-commands.md) to identify containers and check resource usage.
