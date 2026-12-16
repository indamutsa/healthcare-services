# Airflow and Kubeflow orchestration

Level 5 runs Airflow 2.7.3 with LocalExecutor and a PostgreSQL metadata database. Compose starts an init service, the webserver and the scheduler. The image copies the `dags/`, `plugins/` and `config/` folders from this directory. New DAGs are paused at creation. Credentials, the Fernet key and the webserver secret key come from environment variables in `.env`; none is stored in the image or in these files.

```bash
./pipeline-manager.sh --start --level 5
./pipeline-manager.sh -hs --level 5
curl -fsS http://localhost:8085/health
docker compose exec airflow-scheduler airflow dags list
docker compose exec airflow-scheduler airflow dags list-import-errors
```

Use the webserver at http://localhost:8085 to inspect DAGs, task states and logs. See the [DAG catalog](AIRFLOW_TASKS_CATALOG.md).

## Scheduled DAG

`feature_engineering_schedule` is the only DAG in `airflow/dags/`. It runs once a day for a logical date and has three tasks:

1. `check_silver_input` fails unless `processed/patient_vitals_stream/processing_date=<date>/` in the bucket holds non-empty parquet files.
2. `run_feature_engineering` starts the feature-engineering image with `PROCESS_DATE=<date>`, the variable that `applications/feature-engineering/pipeline.py` reads. The task fails if the container exits non-zero.
3. `verify_feature_output` fails unless `features/offline/date=<date>/` holds non-empty parquet files.

Prerequisites for a run:

- Airflow variable `feature_engineering_image` set to the image built for the `feature-engineering` service (`airflow variables set feature_engineering_image <image:tag>`).
- Scheduler environment variables `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET`, `REDIS_HOST`, `REDIS_PORT` and `REDIS_PASSWORD`, the names the feature-engineering service reads. The DAG passes them to the job container when the task starts, so they do not appear in rendered task fields.
- Access from the scheduler container to a Docker daemon, and `FEATURE_ENGINEERING_DOCKER_NETWORK` set to a Docker network that reaches MinIO and Redis. Mounting the Docker socket gives the scheduler control of the host's containers, so enable it only on a development machine.

The checked-in Compose file does not provide these settings for `airflow-scheduler` yet. Until it does, the DAG imports cleanly and its first task fails with a message naming the missing variable.

To inspect runs and the scheduler:

```bash
docker compose exec airflow-scheduler airflow dags list-runs -d feature_engineering_schedule
docker compose logs --tail 50 airflow-scheduler
```

Rebuild the Airflow images to refresh baked-in files after editing a DAG or plugin:

```bash
docker compose build airflow-webserver airflow-scheduler
docker compose up -d airflow-webserver airflow-scheduler
```

## Examples

The other DAGs, and the simulated operators, hooks and sensors they use, are in [`airflow/examples/`](airflow/examples/). Each file starts with a header that says its steps are simulated. They are outside `dags/`, so Airflow neither loads nor schedules them, and the image does not include them. Their task graphs are a reference for structure only. The catalog lists each one.

## Configuration files

[`airflow/config/`](airflow/config/) holds examples for connections, pools and variables. All three parse as YAML. Nothing in the repository imports them, and Airflow does not read them. Create the entries you need with the Airflow CLI or the webserver. Values written as `${NAME}` in `connections.yaml` stand for environment variables from `.env`; substitute them when you create a connection, and keep credentials out of the file. `airflow.cfg` is a reference copy without credentials. Compose configures the running services through `AIRFLOW__*` environment variables.

## Kubeflow

The [Kubeflow directory](kubeflow/) is a pipeline sketch, not a deployed workflow. Its component functions are placeholders that print what they would do and return fixed values, so no metric or model path from them is a measurement or a real artifact. Nothing in Compose or CI runs, compiles or deploys them. The pipelines use the Kubeflow Pipelines v1 SDK (`kfp==1.8.22`, listed in [`kubeflow/requirements.txt`](kubeflow/requirements.txt)); a missing SDK raises an import error. In the training and hyperparameter pipelines, the registration step sits inside `dsl.Condition` and runs only when the evaluated accuracy reaches the `min_accuracy` pipeline parameter. Kubeflow itself is not part of the local Compose stack.

## Tests

The layout and safety checks run with pytest only, no Airflow install:

```bash
pytest tests/unit/orchestration -v
```

The DAG import and structure checks need Airflow 2.7.3 and the packages in `airflow/requirements.txt`. They skip when Airflow is missing unless `REQUIRE_AIRFLOW=1` is set, which turns the missing install into a failure (use it in the CI job that installs Airflow):

```bash
REQUIRE_AIRFLOW=1 pytest orchestration/airflow/tests/test_dags.py -v
```
