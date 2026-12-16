"""DAG import and structure checks. They need Airflow 2.7.3 and orchestration/airflow/requirements.txt.

Without Airflow the tests skip. Set REQUIRE_AIRFLOW=1 (as the CI job that installs Airflow does)
to turn a missing install into a failure, so the checks cannot be skipped by accident.
"""
import os
from pathlib import Path

import pytest

AIRFLOW_DIR = Path(__file__).resolve().parents[1]
DAGS_DIR = AIRFLOW_DIR / "dags"
PLUGINS_DIR = AIRFLOW_DIR / "plugins"
DAG_ID = "feature_engineering_schedule"
EXPECTED_TASKS = ["check_silver_input", "run_feature_engineering", "verify_feature_output"]


@pytest.fixture(scope="module")
def dagbag():
    if os.environ.get("REQUIRE_AIRFLOW") == "1":
        from airflow.models import DagBag
    else:
        DagBag = pytest.importorskip("airflow.models").DagBag
    return DagBag(dag_folder=str(DAGS_DIR), include_examples=False)


def test_dagbag_imports_without_errors(dagbag):
    assert dagbag.import_errors == {}


def test_only_the_feature_dag_is_loaded(dagbag):
    assert sorted(dagbag.dag_ids) == [DAG_ID]


def test_feature_dag_has_the_expected_tasks(dagbag):
    dag = dagbag.get_dag(DAG_ID)
    assert dag is not None
    assert sorted(dag.task_ids) == sorted(EXPECTED_TASKS)


def test_feature_dag_runs_the_checks_around_the_job_in_order(dagbag):
    dag = dagbag.get_dag(DAG_ID)
    check, run, verify = (dag.get_task(task_id) for task_id in EXPECTED_TASKS)
    assert check.downstream_task_ids == {run.task_id}
    assert run.downstream_task_ids == {verify.task_id}
    assert verify.downstream_task_ids == set()


def test_feature_dag_passes_the_logical_date_as_process_date(dagbag):
    run = dagbag.get_dag(DAG_ID).get_task("run_feature_engineering")
    assert run.environment["PROCESS_DATE"] == "{{ ds }}"


def test_feature_dag_scheduling_settings(dagbag):
    dag = dagbag.get_dag(DAG_ID)
    assert dag.schedule_interval == "@daily"
    assert dag.catchup is False
    assert dag.max_active_runs == 1


def test_dags_folder_holds_no_simulated_dags():
    assert sorted(path.name for path in DAGS_DIR.glob("*.py")) == ["feature_engineering_schedule.py"]


def test_plugin_files_exist():
    assert (PLUGINS_DIR / "__init__.py").is_file()
    assert (PLUGINS_DIR / "mlflow_operator.py").is_file()
