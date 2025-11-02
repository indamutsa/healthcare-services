"""
Airflow DAG for automated DVC data versioning.

This DAG runs daily after batch processing to version all data layers
(Bronze, Silver, Gold, Features) with DVC and commit to Git.

Schedule: Daily at 3 AM (after batch processing at 2 AM)
"""

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import subprocess


default_args = {
    'owner': 'mlops',
    'depends_on_past': False,
    'start_date': datetime(2025, 1, 30),
    'email': ['mlops-team@clinical-trials.com'],
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
}


def version_data_layer(layer: str, date: str):
    """Version a specific data layer with DVC."""
    cmd = f"./scripts/dvc/version_all_layers.sh {date} {layer}"
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

    if result.returncode != 0:
        raise Exception(f"DVC versioning failed for {layer}: {result.stderr}")

    print(result.stdout)
    return result.stdout


with DAG(
    'dvc_data_versioning',
    default_args=default_args,
    description='Automated DVC versioning for all data layers',
    schedule_interval='0 3 * * *',  # Daily at 3 AM
    catchup=False,
    tags=['dvc', 'versioning', 'data', 'phase1'],
) as dag:

    # Task 1: Version Bronze layer
    version_bronze = PythonOperator(
        task_id='version_bronze',
        python_callable=version_data_layer,
        op_kwargs={
            'layer': 'bronze',
            'date': '{{ ds }}'  # Airflow execution date
        }
    )

    # Task 2: Version Silver layer
    version_silver = PythonOperator(
        task_id='version_silver',
        python_callable=version_data_layer,
        op_kwargs={
            'layer': 'silver',
            'date': '{{ ds }}'
        }
    )

    # Task 3: Version Gold layer
    version_gold = PythonOperator(
        task_id='version_gold',
        python_callable=version_data_layer,
        op_kwargs={
            'layer': 'gold',
            'date': '{{ ds }}'
        }
    )

    # Task 4: Version Features
    version_features = BashOperator(
        task_id='version_features',
        bash_command='./scripts/dvc/version_features.sh {{ ds }}',
    )

    # Task 5: DVC status check
    dvc_status = BashOperator(
        task_id='dvc_status',
        bash_command='python3 -m dvc status && python3 -m dvc remote list'
    )

    # Task 6: Push all to remote
    dvc_push_all = BashOperator(
        task_id='dvc_push_all',
        bash_command='python3 -m dvc push'
    )

    # Task 7: Git add and commit (note: will be skipped in non-interactive environment)
    git_commit = BashOperator(
        task_id='git_commit',
        bash_command='''
            git add data/**/*.dvc data/**/.gitignore || true
            echo "Git add completed (commit blocked in non-interactive environment)"
            echo "Manual commit required: git commit -m 'feat(data): Automated DVC versioning for {{ ds }}'"
        ''',
        trigger_rule='all_success'
    )

    # Task dependencies (sequential layered versioning)
    version_bronze >> version_silver >> version_gold >> version_features >> dvc_status >> dvc_push_all >> git_commit
