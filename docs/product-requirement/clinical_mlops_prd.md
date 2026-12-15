# Clinical trial adverse-event prediction requirements

The project evaluates whether vitals, lab results and medication records can support a 24-hour adverse-event risk score. The [local stack](../architecture/system-overview.md) uses synthetic data. Validation on real patient data and clinical deployment require separate approval and evidence.

## Functional requirements

| Area | Requirement |
| --- | --- |
| Ingestion | Ingest site payloads via the gateway and consume synthetic event topics in Kafka. Preserve raw events for replay and validate timestamps and schemas when processing. |
| Processing | Deduplicate and standardise records to partitioned Parquet. Retain Spark checkpoints for streaming consumers. |
| Features | Compute rolling vital-sign summaries, lab indicators, medication features and patient context. Make dated observations available offline and the latest patient features available online. |
| Training | Create chronological train, validation and test sets. Record preprocessing, data range, configuration, metrics and artifacts in MLflow. Use `adverse_event_24h` as the binary target. |
| Evaluation | Report AUROC, precision, recall and false-positive trade-offs. Assess the rare positive class and check for leakage across time splits. |
| Serving | Accept one or more feature records, return a risk score and model version, and expose readiness and health endpoints. |
| Monitoring | Collect request latency and data quality metrics. Define drift alerts, model comparison criteria and retraining triggers. |
| Reproducibility | Record the code revision, feature configuration and input dataset version for each registered model. DVC-based tracking and automated retraining are design requirements. |

## Evaluation targets

These are acceptance targets for a future evaluated deployment. The local repository gives no measured result for these targets.

| Measure | Target |
| --- | --- |
| Holdout AUROC | At least 0.80 |
| Calibration error | Below 0.05 |
| AUROC difference across age and gender groups | Below 0.05 |
| Prediction latency | Below 200 ms at p99 |
| Rollback time | Below five minutes |
| Service availability | At least 99.5% |
| Retraining trigger | Within two hours of confirmed performance degradation |
| Prediction lineage | Trace a prediction to a model version, training run and versioned inputs |

Use chronological evaluation to avoid learning from future observations. Compare candidates with the active model on the same holdout set. The promotion requirement calls for at least 2% improvement in AUROC and a recorded comparison in MLflow.

Monitor rolling seven-day AUROC and feature distributions. The proposed retraining policy evaluates performance every six hours, flags AUROC below 0.80, and triggers retraining after two consecutive checks below that threshold. It calls for immediate retraining below 0.75. The proposed feature drift trigger is a KS statistic above 0.2 for more than five features. These thresholds describe the intended policy. The local monitoring service does not compute them.

## Deployment and audit requirements

Verify model behaviour in staging before promotion. Require authenticated API access, encrypted transport and storage, rollback, and a prediction audit record with patient ID, timestamp, output and model version. The design calls for seven-year raw data retention and two-year model retention. Verify the required controls before using patient data. Airflow and Kubeflow examples are starting points for integration work. The [DAG catalog](../../orchestration/AIRFLOW_TASKS_CATALOG.md) identifies simulated tasks.
