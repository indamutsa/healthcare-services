# Infrastructure Layer Scripts

Level 0 (Infrastructure) shell modules and shared utilities used by `pipeline-manager.sh`.

## Directory Layout

| Path | Role |
|------|------|
| `scripts/common/config.sh` | Level definitions, service and container mappings, ports, timeouts, and color variables |
| `scripts/common/utils.sh` | Logging helpers, Docker Compose wrappers, wait loops, and service status helpers |
| `scripts/common/validation.sh` | Level, flag, and Docker pre-flight checks |
| `scripts/infrastructure/manage.sh` | Level 0 start, stop, restart, rebuild, status, and service URL display |
| `scripts/infrastructure/init-minio.sh` | MinIO client alias, buckets (`clinical-mlops`, `mlflow-artifacts`, `dvc-storage`), policies, and prefixes |
| `scripts/infrastructure/init-postgres.sh` | PostgreSQL readiness checks, database setup, and inspection for MLflow and Airflow |
| `scripts/infrastructure/init-kafka.sh` | Kafka readiness checks, clinical topic creation, consumer group helpers, and topic stats |
| `scripts/infrastructure/health-checks.sh` | Health checks for MinIO, Kafka, PostgreSQL, and Redis |

## Services and Ports

| Service | Port | Purpose | Helper Script |
|---------|------|---------|---------------|
| MinIO | 9000 / 9001 | S3-compatible object storage and console | `init-minio.sh` |
| PostgreSQL (MLflow) | 5432 | MLflow tracking database (`mlflow`) | `init-postgres.sh` |
| PostgreSQL (Airflow) | 5433 | Airflow metadata database (`airflow`) | `init-postgres.sh` |
| Redis | 6379 | Online feature store | - |
| Redis Insight | 5540 | Redis UI | - |
| Zookeeper | 2181 | Kafka coordination | - |
| Kafka | 9092 | Message broker | `init-kafka.sh` |
| Kafka UI | 8090 | Kafka web UI | - |

`minio-setup` runs as a one-time setup container defined in `LEVEL_SETUP_SERVICES[0]`.

## Script Details

### `scripts/common/`

- `config.sh`: Defines `LEVEL_SERVICES`, `LEVEL_SERVICE_NAMES`, `LEVEL_SETUP_SERVICES`, `LEVEL_PROFILES`, `LEVEL_NAMES`, `LEVEL_DEPENDENCIES`, and connection defaults (`MINIO_*`, `POSTGRES_*`, `KAFKA_*`, `REDIS_*`, `DEFAULT_TIMEOUT`).
- `utils.sh`: Exports `print_header`, `print_level_header`, `log_info`, `log_success`, `log_warning`, `log_error`, `check_service_running`, `check_level_running`, `get_level_status`, `docker_compose_up`, `docker_compose_down`, `docker_compose_build`, `wait_for_service`, `wait_for_services`, `wait_for_level`, `count_running_services`, `count_total_services`, and `is_valid_level`.
- `validation.sh`: Exports `validate_level`, `validate_management_commands`, `check_docker_running`, `check_docker_compose`, `check_compose_file`, `run_preflight_checks`, `show_level_error`, `show_dependency_error`, and `show_conflict_error`.

### `scripts/infrastructure/manage.sh`

Sources `init-minio.sh`, `init-postgres.sh`, `init-kafka.sh`, and `health-checks.sh`, and exports:

- `start_infrastructure [force_recreate]` - Start Level 0 services via `docker_compose_up 0`
- `stop_infrastructure` - Stop Level 0 services; named volumes are never removed
- `restart_infrastructure` - Stop without removing volumes, wait 5s, and start again
- `rebuild_infrastructure` - Stop, rebuild images, and force-recreate containers
- `show_infrastructure_status` - Print running/stopped state for each Level 0 service
- `show_service_urls` - Print local URLs for running Level 0 services (credentials are the values in `.env`)

### `scripts/infrastructure/init-minio.sh`

Checks the `myminio` alias inside the `minio` container (defined from `MINIO_ACCESS_KEY` / `MINIO_SECRET_KEY` in `.env`), creates the buckets listed in `MINIO_BUCKETS` (`clinical-mlops`, `mlflow-artifacts`, `dvc-storage`) with anonymous access disabled, and initializes prefixes in `clinical-mlops` (`raw`, `processed`, `features/online`, `features/offline`, `models`, `artifacts`).

Exported functions: `initialize_minio`, `check_minio_health`, `list_minio_buckets`, `show_bucket_contents`, `create_bucket`, `configure_minio_alias`, `check_bucket_exists`.

### `scripts/infrastructure/init-postgres.sh`

Waits for `postgres-mlflow` (port 5432) and `postgres-airflow` (port 5433), creates databases if absent, enables `pg_trgm` on the MLflow database, and reports database size and tables.

Exported functions: `initialize_postgres_mlflow`, `initialize_postgres_airflow`, `initialize_all_postgres`, `check_postgres_mlflow_ready`, `check_postgres_airflow_ready`, `show_mlflow_db_info`, `show_airflow_db_info`, `show_all_db_info`.

### `scripts/infrastructure/init-kafka.sh`

Manages Kafka broker readiness, topic lifecycle, consumer groups, and message counts.

Topics created by `create_clinical_topics`:

| Topic | Partitions | Replication Factor | Retention | Purpose |
|-------|------------|--------------------|-----------|---------|
| `patient-vitals` | 6 | 1 | 7 days | Real-time patient vitals |
| `lab-results` | 3 | 1 | 30 days | Lab test results |
| `clinical-events` | 3 | 1 | 90 days | Clinical encounters and events |
| `clinical-alerts` | 2 | 1 | 30 days | Alerts and notifications |
| `feature-updates` | 3 | 1 | 7 days | Feature store updates |
| `model-predictions` | 3 | 1 | 7 days | Model prediction outputs |
| `data-quality-events` | 2 | 1 | 30 days | Data quality events |

Exported functions: `initialize_kafka`, `wait_for_kafka`, `check_kafka_ready`, `create_topic`, `delete_topic`, `list_topics`, `describe_topic`, `create_clinical_topics`, `show_topic_stats`, `get_topic_message_count`, `consume_topic`, `list_consumer_groups`, `describe_consumer_group`, `reset_consumer_group`, `check_topic_exists`.

### `scripts/infrastructure/health-checks.sh`

Runs connectivity and resource checks across MinIO, Kafka/Zookeeper, PostgreSQL (MLflow and Airflow), and Redis, reporting pass, fail, and warning counts.

Exported functions: `run_infrastructure_health_checks`, `quick_infrastructure_status`, `check_data_accessibility`, `run_check`, `check_minio`, `check_kafka`, `check_postgres`, `check_redis`.

## Usage

### Via `pipeline-manager.sh`

Management flags (`--start`, `--stop`, `--restart-rebuild`, `--clean`, `--reset`) are mutually exclusive; only one may be passed per invocation. Information flags (`-h`/`--health-check`, `-s`/`--summary`, `-v`/`--visualize`, `-l`/`--logs`) can be combined.

```bash
# Start Level 0 services
./pipeline-manager.sh --start --level 0

# Start and run health checks with summary
./pipeline-manager.sh --start --level 0 -hs

# Check status or health only
./pipeline-manager.sh --level 0 -s
./pipeline-manager.sh --level 0 -h

# Rebuild Level 0 containers
./pipeline-manager.sh --restart-rebuild --level 0

# Stop Level 0 services
./pipeline-manager.sh --stop --level 0

# Remove Level 0 containers (volumes are kept)
./pipeline-manager.sh --clean --level 0

# Remove the whole Compose project and its named volumes (lists them and asks for confirmation)
./pipeline-manager.sh --reset
```

### Calling Functions Directly

Source the common scripts first, then source the infrastructure module you need:

```bash
source ./scripts/common/config.sh
source ./scripts/common/utils.sh
source ./scripts/infrastructure/manage.sh

start_infrastructure false
run_infrastructure_health_checks
show_infrastructure_status
```

Helper examples:

```bash
# Kafka topics and stats
source ./scripts/common/config.sh
source ./scripts/common/utils.sh
source ./scripts/infrastructure/init-kafka.sh
list_topics
show_topic_stats

# MinIO buckets
source ./scripts/infrastructure/init-minio.sh
list_minio_buckets

# PostgreSQL database info
source ./scripts/infrastructure/init-postgres.sh
show_all_db_info
```
