# Testing strategy

Run commands from the repository root unless a subshell selects a service directory.

| Suite | Coverage in the tree | Command |
| --- | --- | --- |
| CI lint | Syntax and undefined-name checks for Python, plus parsing the Compose and model training YAML files. | `ruff check --select E9,F63,F7,F82 applications/ tests/` |
| Python unit tests | `tests/unit/test_config_loader.py` covers environment expansion and model configuration. | `pytest tests/unit -v` |
| Airflow DAG tests | `orchestration/airflow/tests/test_dags.py` checks DAG imports, structure and schedules. Airflow-dependent checks skip without Airflow. | `python3 -m unittest discover -s orchestration/airflow/tests` with the project Airflow dependencies installed. |
| Gateway Java tests | Spring context and controller and service behavior in `applications/clinical-data-gateway/src/test/`. | `mvn -f applications/clinical-data-gateway/pom.xml test` |
| Lab processor Java tests | Spring context test in `applications/lab-results-processor/src/test/`. | `mvn -f applications/lab-results-processor/pom.xml test` |
| Local health | The manager dispatches checks for Levels 0–5 and 9. Use direct Level 6 probes and Kubernetes status for Level 7. | See [runbooks](runbooks.md) for checks and [Level 0–4 verification](../../docs/testing/LEVEL0-4_TEST_GUIDE.md) for data checks. |

CI runs the lint and Python unit-test rows. Use Python 3.11 for CI parity and JDK 17 for the Maven suites. Install PyYAML for the config tests and YAML parsing.

## Regression coverage

- Put small Python unit tests under `tests/unit/` so CI discovers them. Use synthetic fixtures and replace network calls in unit tests.
- For changes to ingestion or storage contracts, use representative old and new messages or partitions. Verify downstream parsing, partition layout and replay behavior.
- For training and serving changes, verify feature order and label handling, then register and load a model locally. For Level 9 changes, cover routing, SQL rejection and result limits, auth errors, citations and thread continuity as applicable.
- For Airflow changes, cover DAG import and the changed task dependencies or schedule. For Java changes, exercise controller validation or the affected service or listener behavior.
