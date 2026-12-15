# Testing strategy

Run commands from the repository root unless a subshell selects a service directory.

| Suite | Coverage in the tree | Command |
| --- | --- | --- |
| Lint | Syntax and undefined-name checks (`E9,F63,F7,F82`) for Python in `applications/`, `orchestration/` and `tests/`. | `ruff check --select E9,F63,F7,F82 applications/ orchestration/ tests/` |
| Python unit tests | `tests/unit/` has no live services. Files by folder are listed below. | `pytest tests/unit -v` |
| Airflow DAG tests | `orchestration/airflow/tests/test_dags.py` loads `orchestration/airflow/dags` with Airflow's `DagBag` and checks imports, the task list and the schedule. Without Airflow the tests skip; `REQUIRE_AIRFLOW=1` makes a missing install a failure. | `REQUIRE_AIRFLOW=1 pytest orchestration/airflow/tests` with `apache-airflow==2.7.3` and `orchestration/airflow/requirements.txt` installed. |
| Gateway Java tests | Spring context and controller and service behavior in `applications/clinical-data-gateway/src/test/`. | `mvn -B -q test` in `applications/clinical-data-gateway` |
| Lab processor Java tests | Spring context test in `applications/lab-results-processor/src/test/`. | `mvn -B -q test` in `applications/lab-results-processor` |
| Shell and YAML | `bash -n` and `shellcheck -S error` on every `*.sh`; PyYAML parsing of Compose files, Kubernetes manifests and monitoring configs; `kustomize build` for each overlay. | Run by the `shell`, `yaml` and `kustomize` CI jobs. |
| Secret scan | gitleaks over the full history. | Run by the `gitleaks` CI job. |
| Local health | The manager dispatches checks for Levels 0–6 and 9. Use Kubernetes status for Level 7. | See [runbooks](runbooks.md) for checks and [Level 0–4 verification](../../docs/testing/LEVEL0-4_TEST_GUIDE.md) for data checks. |

## Unit test files

| File | What it covers |
| --- | --- |
| `tests/unit/test_config_loader.py` | Environment expansion and loading of the model configuration. |
| `tests/unit/data/test_label_window.py` | The forward 24-hour label: window edges, events across midnight and open follow-up. |
| `tests/unit/data/test_point_in_time.py` | Point-in-time lab joins, windowed counts and online-store update rules. |
| `tests/unit/data/test_offset_bookkeeping.py` | Kafka consumer commits only offsets that were persisted. |
| `tests/unit/ml/test_training_checks.py` | Dataset checks and registration gates. |
| `tests/unit/ml/test_probability_wrapper.py` | Schema validation and positive-class probability output of the registered artifact. |
| `tests/unit/serving/test_scoring.py` | Cache keys, cached-score handling and probability checks. |
| `tests/unit/orchestration/test_airflow_layout.py` | Static checks of the orchestration folder; no Airflow needed. |
| `tests/unit/rag/test_rag_sql_guard.py` | The SQL guard on the clinical RAG service (needs `sqlglot`). |
| `tests/unit/rag/test_rag_auth_and_threads.py` | Bearer authentication, principal derivation and thread scoping. |
| `tests/unit/rag/test_rag_readiness.py` | The `/ready` evaluation logic. |
| `tests/unit/rag/test_rag_staged_swap.py` | Staged publish of ingested data, with a fake database connection. |
| `tests/unit/rag/test_golden_scorer.py` | The golden question set and its scorer, run against in-memory SQLite. |

CI runs every row except local health. Use Python 3.11 for CI parity and JDK 17 for the Maven suites. The unit tests need `pytest`, `pandas`, `numpy`, `pyyaml` and `sqlglot`.

## Regression coverage

- Put small Python unit tests under `tests/unit/` so CI discovers them. Use synthetic fixtures and replace network calls in unit tests. The data folder is un-ignored in `.gitignore` because `**/data/` is otherwise excluded.
- For changes to ingestion or storage contracts, use representative old and new messages or partitions. Verify downstream parsing, partition layout and replay behavior.
- For training and serving changes, verify feature order and label handling, then register and load a model locally. For Level 9 changes, cover routing, SQL rejection and result limits, auth errors, citations and thread continuity as applicable.
- For Airflow changes, cover DAG import and the changed task dependencies or schedule. For Java changes, exercise controller validation or the affected service or listener behavior.
