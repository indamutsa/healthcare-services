# Airflow DAG catalog

## Scheduled DAG

One DAG is loaded from the `dags/` folder. New DAGs are paused by default in Compose.

| DAG ID | Schedule | Scope |
| --- | --- | --- |
| [`feature_engineering_schedule`](airflow/dags/feature_engineering_schedule.py) | Daily | Checks that the Silver vitals partition for the run date has data files, runs the feature-engineering image with `PROCESS_DATE` set to the logical date, then checks that the offline partition for that date has data files. A missing input, a non-zero exit, or a missing output fails the run. |

## Example DAGs

The DAGs in [`airflow/examples/`](airflow/examples/) are outside the `dags/` folder, so Airflow does not load them and the image does not copy them. Their steps return fixed or random values, and each file starts with `# Example DAG: steps are simulated; not scheduled.` They show task shape only. A run would succeed without measuring anything.

| DAG ID | Schedule in the file | What it shows |
| --- | --- | --- |
| [`clinical_data_pipeline`](airflow/examples/data_pipeline.py) | Every 6 hours | Ingestion, processing, training and deployment task layout with simulated steps. |
| [`data_quality_monitoring`](airflow/examples/data_quality.py) | Every 4 hours | Simulated data quality checks and report. |
| [`feature_backfill`](airflow/examples/feature_backfill.py) | Manual | Simulated extraction, validation and feature-store load. |
| [`feature_engineering_pipeline`](airflow/examples/feature_engineering_pipeline.py) | Every 6 hours | Simulated Silver checks, feature computation and store validation. |
| [`model_monitoring`](airflow/examples/model_monitoring.py) | Every 2 hours | Simulated performance and drift checks. |
| [`scheduled_retraining`](airflow/examples/scheduled_retraining.py) | Every 7 days | Simulated evaluation, promotion and rollback conditions. |

The operators, hooks and sensors the examples use are in [`airflow/examples/simulated/`](airflow/examples/simulated/) and [`airflow/examples/sensors/`](airflow/examples/sensors/). They log simulated results. The MLflow operators in [`airflow/plugins/mlflow_operator.py`](airflow/plugins/mlflow_operator.py) call MLflow and are the only plugin module loaded by the image.

For local application jobs, use the [pipeline manager](../docs/manage-pipeline/README.md). Check DAG import errors and task logs before relying on a DAG.
