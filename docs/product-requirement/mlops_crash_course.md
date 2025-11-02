# MLOps Crash Course

A rapid overview for teams new to the Clinical Trials MLOps Platform.

## Key Concepts
- **Levels**: Eight-tier architecture that isolates responsibilities and enforces dependencies.
- **Lineage**: DVC + MLflow provide end-to-end traceability for datasets and models.
- **Automation Loop**: EvidentlyAI drift alerts feed Airflow/Kubeflow retraining workflows and GitOps promotions.
- **Progressive Delivery**: Argo Rollouts ensures safe rollouts with automated rollback triggers.

## Essential Tools
| Tool | Purpose |
|------|---------|
| `pipeline-manager.sh` | Start, stop, and inspect platform levels locally |
| DVC | Data version control for bronze/silver/gold/features |
| MLflow | Experiment tracking and model registry |
| Kubeflow Pipelines | Training orchestration |
| KServe | Production model serving |
| Prometheus/Grafana | Metrics and dashboards |
| EvidentlyAI | Drift monitoring |

## Getting Started Checklist
1. Read `README.md` and `docs/architecture/mlops_architecture.md`.
2. Run Levels 0-2 locally and ingest sample data.
3. Execute the Level 4 test plan in `docs/testing/LEVEL4_MODEL_TRAINING_SERVING.md`.
4. Review runbooks relevant to your role before touching production systems.

Refer back to this crash course when onboarding new contributors.
