# Useful `pipeline-manager.sh` Commands

| Goal | Command | Notes |
|------|---------|-------|
| Start infrastructure | `./pipeline-manager.sh --start --level 0` | Initializes storage, messaging, and metadata services |
| Launch ingestion + processing | `./pipeline-manager.sh --start --level 2 --summary` | Includes level summary without opening browsers |
| Run feature validation | `./pipeline-manager.sh --start --level 3 --visualize` | Generates CLI visualization of feature freshness |
| Rebuild ML pipeline services | `./pipeline-manager.sh --restart-rebuild --level 4` | Rebuilds images before bringing them back up |
| Tail logs | `./pipeline-manager.sh --logs --level 5` | Streams Airflow + Kubeflow logs |
| Health check | `./pipeline-manager.sh --health-check --level 6` | Aggregates Prometheus/Grafana/Evidently status |
| Clean all | `./pipeline-manager.sh --clean --level all` | Stops containers and prunes volumes |

Combine flags as needed (e.g., `--start --level 4 --health-check`).
