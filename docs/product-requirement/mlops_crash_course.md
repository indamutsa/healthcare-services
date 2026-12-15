# MLOps concepts in this repository

| Concept | Example in the local stack |
| --- | --- |
| Streaming and batch | Spark consumes vitals and adverse events directly from Kafka. The batch job reads raw lab and medication objects from MinIO. |
| Offline and online features | Dated Parquet partitions feed model training. Redis hashes provide patient lookups. |
| Label window | For an observation, `adverse_event_24h` represents an event in the next 24 hours. |
| Temporal split | Training orders observations by time before splitting into training, validation and test sets. |
| Experiment tracking | MLflow records dataset details, parameters, evaluation metrics and artifacts. |
| Registry stage | Model serving loads the version in the configured MLflow stage. |
| Serving cache | Redis can cache predictions for the same feature payload and model version. |
| Orchestration | Airflow displays schedules and task dependencies. Several tasks demonstrate sequencing with simulated values. |

Trace the data paths in the [architecture guide](../architecture/system-overview.md). Use the [Level 4 verification procedure](../testing/LEVEL4_MODEL_TRAINING_SERVING.md) to follow one training run into the prediction API.
