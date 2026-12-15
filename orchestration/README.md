# Airflow and Kubeflow orchestration

Level 5 runs Airflow 2.7.3 with LocalExecutor and a PostgreSQL metadata database. Compose starts an init service, the webserver and the scheduler. The Airflow image includes the DAGs, plugins and configuration files from this directory. New DAGs are paused at creation.

```bash
./pipeline-manager.sh --start --level 5
./pipeline-manager.sh -hs --level 5
curl -fsS http://localhost:8085/health
docker compose exec airflow-scheduler airflow dags list
docker compose exec airflow-scheduler airflow dags list-import-errors
```

Use the webserver at http://localhost:8085 to inspect DAGs, task states and logs. See the [DAG catalog](AIRFLOW_TASKS_CATALOG.md) for schedules and simulation limits. To inspect the runs for a specific DAG or check the scheduler:

```bash
docker compose exec airflow-scheduler airflow dags list-runs -d feature_backfill
docker compose logs --tail 50 airflow-scheduler
```

Rebuild the Airflow images to refresh baked-in files after editing a DAG or plugin:

```bash
docker compose build airflow-webserver airflow-scheduler
docker compose up -d airflow-webserver airflow-scheduler
```

The [configuration directory](airflow/config/) contains examples for connections, pools and variables. Compose initializes the database and creates the local admin account. Configure the entries required by a DAG in Airflow before enabling it. The example variable file contains an unquoted value ending in a colon and needs correction before a YAML parser can load it.

The [Kubeflow directory](kubeflow/) contains training, deployment, A/B test and hyperparameter search pipeline definitions. Several component functions return placeholder results. The local Compose stack includes Airflow. Kubeflow requires a separate installation.

Run the DAG definition checks in a Python environment with Airflow installed:

```bash
python -m unittest orchestration/airflow/tests/test_dags.py
```
