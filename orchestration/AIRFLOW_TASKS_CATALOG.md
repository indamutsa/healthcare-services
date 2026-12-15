# Airflow DAG catalog

The schedules are defined in the DAG files. New DAGs are paused by default in Compose. A DAG run can succeed when its tasks return simulated results.

| DAG ID | Schedule | Scope |
| --- | --- | --- |
| [`clinical_data_pipeline`](airflow/dags/data_pipeline.py) | Every 6 hours | Ingestion, processing, training and deployment workflow. Includes simulated checks and custom operators with placeholder results. |
| [`data_quality_monitoring`](airflow/dags/data_quality.py) | Every 4 hours | Simulated data quality checks and report. |
| [`feature_backfill`](airflow/dags/feature_backfill.py) | Manual | Simulated extraction, validation and feature-store load. |
| [`feature_engineering_pipeline`](airflow/dags/feature_engineering_pipeline.py) | Every 6 hours | Simulated Silver checks, feature computation and store validation. |
| [`feature_engineering_schedule`](airflow/dags/feature_engineering_schedule.py) | Hourly | Defines a Docker task and output validation. The task's command-line options and config path differ from those of the included feature-engineering container. |
| [`model_monitoring`](airflow/dags/model_monitoring.py) | Every 2 hours | Simulated performance and drift checks. |
| [`scheduled_retraining`](airflow/dags/scheduled_retraining.py) | Every 7 days | Simulated evaluation, promotion and rollback conditions. |

For local application jobs, use the [pipeline manager](../docs/manage-pipeline/README.md). Check DAG import errors and task logs before using a DAG to validate an integration.
