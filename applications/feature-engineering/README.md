# Feature engineering

The PySpark pipeline builds rolling vital-sign statistics, lab and medication features, patient context and derived features. [features.yaml](config/features.yaml) defines feature groups, 1-, 6- and 24-hour rolling windows and the 24-hour adverse-event label window. Lab, medication and adverse-event inputs are optional in the pipeline. Vitals are required.

From the repository root:

```bash
./pipeline-manager.sh --start --level 3
docker compose logs --tail 50 feature-engineering
./pipeline-manager.sh --monitor-feature-pipeline --level 3
```

Set `PROCESS_DATE` before starting the feature-engineering service to select a date. The application defaults to the current UTC date.

| Output | Location |
| --- | --- |
| Offline features | Snappy-compressed Parquet at `s3a://clinical-mlops/features/offline/date=YYYY-MM-DD/` |
| Online features | Redis hash at `patient:{patient_id}:features`, with a configured TTL of 72 hours |
| Feature metadata | `/app/data/feature_metadata.json` in the container |

Query the offline store with `./pipeline-manager.sh --query-offline-features --level 3`. Query an online patient with `./pipeline-manager.sh --query-online-features PT00042 --level 3` or use Redis Insight at http://localhost:5540. See the [feature-store design](../../docs/product-requirement/feature-store.md) for read and write paths.
