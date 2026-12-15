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
| [Batch](jobs/bronze_to_silver_batch.py) | MinIO raw lab results and medications | Parquet under `processed/lab_results/date=YYYY-MM-DD/` and `processed/medications/date=YYYY-MM-DD/` |

The [batch entrypoint](entrypoint.sh) waits `INTERVAL_MINUTES` between completed runs (default 60). The batch script looks back `PROCESS_HOURS` hours (default 1). Each run processes hour partitions in UTC. The batch writer uses overwrite mode for the date paths, so rerunning an hour can replace data already written at the same date path.

If a run produces no files, check the corresponding raw partition in MinIO. For streaming, check the topic and the checkpoint path in the job log. See the [stack verification guide](../../docs/testing/LEVEL0-4_TEST_GUIDE.md#level-2-spark).
