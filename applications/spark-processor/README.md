# Spark processor

The cluster and job images use Spark 3.5.4 with Java 17. Start the cluster and both processors from the repository root:

```bash
./pipeline-manager.sh --start --level 2
docker compose ps -a spark-master spark-worker spark-streaming spark-batch
docker compose logs --tail 50 spark-streaming spark-batch
```

The Spark master UI is at http://localhost:8080 and the worker UI is at http://localhost:8081. Jobs use the cluster URL `spark://spark-master:7077`.

| Job | Input | Output in `clinical-mlops` |
| --- | --- | --- |
| [Streaming](jobs/bronze_to_silver_streaming.py) | Kafka `patient-vitals` and `adverse-events` | Parquet under `processed/patient_vitals_stream/` and `processed/adverse_events_stream/`, partitioned by `processing_date` |
| [Batch](jobs/bronze_to_silver_batch.py) | MinIO raw lab results and medications | Parquet under `processed/lab_results/date=YYYY-MM-DD/hour=HH/` and `processed/medications/date=YYYY-MM-DD/hour=HH/` |

The [batch entrypoint](entrypoint.sh) waits `INTERVAL_MINUTES` between completed runs (default 60). The batch script processes the hours from `PROCESS_END_HOUR` (UTC, `YYYY-MM-DDTHH`, default the current hour) back `PROCESS_HOURS` hours (default 1). Each Bronze hour is written to its own `date=YYYY-MM-DD/hour=HH/` Silver partition, so rerunning an hour replaces only that hour and never touches the others. Each hour is retried up to `BATCH_MAX_ATTEMPTS` times (default 3, `BATCH_RETRY_SECONDS` apart); hours that still fail are listed and the job exits non-zero.

The S3 endpoint and keys come from `S3_ENDPOINT`, `S3_ACCESS_KEY` and `S3_SECRET_KEY` (set together) for both jobs. The streaming job reads `KAFKA_STARTING_OFFSETS` (default `earliest`, applied only when the checkpoint is new) and `KAFKA_FAIL_ON_DATA_LOSS` (default `true`). Set `KAFKA_FAIL_ON_DATA_LOSS=false` only for a development stack where topics are recreated. Both images run as the unprivileged `spark` user.

If a run produces no files, check the corresponding raw partition in MinIO. For streaming, check the topic and the checkpoint path in the job log. See the [stack verification guide](../../docs/testing/LEVEL0-4_TEST_GUIDE.md#level-2-spark).
