"""Daily feature engineering DAG.

Runs the feature-engineering image once per day with PROCESS_DATE set to the run's logical date
(YYYY-MM-DD), which is the contract of applications/feature-engineering/pipeline.py. The job reads
the Silver partitions for that date, writes the offline partition, and updates the online store.

Three tasks, each of which fails the run instead of continuing:
  1. check_silver_input      the Silver vitals partition for the date has data files
  2. run_feature_engineering the job container exits with status 0
  3. verify_feature_output   the offline partition for the date has data files

Settings come from the scheduler's environment, using the names the feature-engineering service
reads: S3_ENDPOINT, S3_ACCESS_KEY, S3_SECRET_KEY, S3_BUCKET, REDIS_HOST, REDIS_PORT, REDIS_PASSWORD.
The Airflow variable feature_engineering_image names the image to run. The optional environment
variable FEATURE_ENGINEERING_DOCKER_NETWORK names the Docker network that reaches MinIO and Redis.
Starting the container needs access to a Docker daemon from the scheduler.
"""
import os
from datetime import datetime, timedelta

import boto3
from airflow import DAG
from airflow.exceptions import AirflowException, AirflowFailException
from airflow.operators.python import PythonOperator
from airflow.providers.docker.operators.docker import DockerOperator

SILVER_PREFIX = "processed/patient_vitals_stream/processing_date={date}/"
FEATURES_PREFIX = "features/offline/date={date}/"
DATA_FILE_SUFFIX = ".parquet"

# Settings the job container receives from the scheduler environment at run time.
JOB_ENV_NAMES = (
    "S3_ENDPOINT", "S3_ACCESS_KEY", "S3_SECRET_KEY", "S3_BUCKET",
    "REDIS_HOST", "REDIS_PORT", "REDIS_PASSWORD",
)

default_args = {
    "owner": "mlops-team",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=15),
}


def _required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise AirflowFailException(f"Environment variable {name} is not set on the scheduler.")
    return value


def _storage_client():
    return boto3.client(
        "s3",
        endpoint_url=_required_env("S3_ENDPOINT"),
        aws_access_key_id=_required_env("S3_ACCESS_KEY"),
        aws_secret_access_key=_required_env("S3_SECRET_KEY"),
    )


def _data_files(prefix: str) -> int:
    """Count non-empty data files under a prefix of the configured bucket."""
    pages = _storage_client().get_paginator("list_objects_v2").paginate(
        Bucket=_required_env("S3_BUCKET"), Prefix=prefix,
    )
    return sum(
        1
        for page in pages
        for item in page.get("Contents", [])
        if item["Key"].endswith(DATA_FILE_SUFFIX) and item["Size"] > 0
    )


def check_silver_input(ds: str, **_context) -> None:
    prefix = SILVER_PREFIX.format(date=ds)
    count = _data_files(prefix)
    if count == 0:
        raise AirflowException(f"No Silver vitals files under {prefix}; upstream processing has not produced {ds}.")


def verify_feature_output(ds: str, **_context) -> None:
    prefix = FEATURES_PREFIX.format(date=ds)
    count = _data_files(prefix)
    if count == 0:
        raise AirflowException(f"The job finished but wrote no feature files under {prefix}.")


class FeatureEngineeringJob(DockerOperator):
    """Runs the job image with storage and Redis settings read at run time.

    The settings are added after templates render, so credentials never appear in rendered fields.
    """

    def execute(self, context):
        self.environment = {**self.environment, **{name: _required_env(name) for name in JOB_ENV_NAMES}}
        return super().execute(context)


with DAG(
    dag_id="feature_engineering_schedule",
    description="Daily feature engineering job for one PROCESS_DATE",
    default_args=default_args,
    start_date=datetime(2025, 1, 1),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    tags=["feature-engineering", "clinical-trials"],
    doc_md=__doc__,
) as dag:
    check_input = PythonOperator(
        task_id="check_silver_input",
        python_callable=check_silver_input,
    )

    run_job = FeatureEngineeringJob(
        task_id="run_feature_engineering",
        image="{{ var.value.feature_engineering_image }}",
        environment={"PROCESS_DATE": "{{ ds }}"},
        network_mode=os.environ.get("FEATURE_ENGINEERING_DOCKER_NETWORK"),
        auto_remove="success",
        mount_tmp_dir=False,
        execution_timeout=timedelta(hours=2),
    )

    verify_output = PythonOperator(
        task_id="verify_feature_output",
        python_callable=verify_feature_output,
    )

    check_input >> run_job >> verify_output
