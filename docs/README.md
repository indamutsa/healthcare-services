# Documentation Index

**Status:** Levels 0–7 done, Level 8 planned.

## `docs/api/` — Service API and data generation notes
- [clinical-gateway-api.md](api/clinical-gateway-api.md) — Maven dependency setup and run notes for `clinical-data-gateway`.
- [data-generation.md](api/data-generation.md) — CLI argument reference for synthetic clinical data generation.
- [lab-processor-api.md](api/lab-processor-api.md) — Lab results processor API notes (placeholder).

## `docs/architecture/` — System architecture documentation
- [data_flow.md](architecture/data_flow.md) — Data flow documentation (placeholder).
- [message-flows.md](architecture/message-flows.md) — Message flow documentation (placeholder).
- [mlops_architecture.md](architecture/mlops_architecture.md) — MLOps architecture documentation (placeholder).
- [model_lifecycle.md](architecture/model_lifecycle.md) — Model lifecycle documentation (placeholder).
- [queue-design.md](architecture/queue-design.md) — Queue design documentation (placeholder).
- [system-overview.md](architecture/system-overview.md) — Complete platform architecture, service access points, and compose reference.

## `docs/debug-ui/` — Web UI access and service inspection guides
- [access-guide.md](debug-ui/access-guide.md) — Dashboard URLs, Kafka and MinIO verification steps, and inspection scripts.
- [inspect-commands.md](debug-ui/inspect-commands.md) — Docker Compose inspection command reference.

## `docs/deployment/` — Container and component deployment references
- [airflow_setup.md](deployment/airflow_setup.md) — Airflow setup guide (placeholder).
- [docker-setup.md](deployment/docker-setup.md) — Docker container and image management cheat sheet.
- [kafka.md](deployment/kafka.md) — Kafka topic, offset, and consumer verification checklist.
- [kubeflow_setup.md](deployment/kubeflow_setup.md) — Kubeflow setup guide (placeholder).
- [kubernetes-setup.md](deployment/kubernetes-setup.md) — Kubernetes setup guide (placeholder).
- [mlflow_setup.md](deployment/mlflow_setup.md) — MLflow setup guide (placeholder).
- [process.md](deployment/process.md) — Example command for running the Kafka producer container.

## `docs/manage-pipeline/` — Level-based pipeline management guides
- [ARCHITECTURE_DIAGRAM.txt](manage-pipeline/ARCHITECTURE_DIAGRAM.txt) — ASCII diagram of level dependencies and `pipeline-manager.sh` workflows.
- [LEVEL_BASED_MANAGEMENT_GUIDE.md](manage-pipeline/LEVEL_BASED_MANAGEMENT_GUIDE.md) — Detailed level-based management guide and service access points.
- [QUICK_REFERENCE.txt](manage-pipeline/QUICK_REFERENCE.txt) — Quick reference card for level commands and access URLs.
- [README.md](manage-pipeline/README.md) — Overview and quick start for level-based pipeline management.
- [SETUP_CHECKLIST.txt](manage-pipeline/SETUP_CHECKLIST.txt) — Step-by-step setup and verification checklist.
- [useful-commands.md](manage-pipeline/useful-commands.md) — Quick container status filter snippet.

## `docs/product-requirement/` — PRDs, planning docs, and design references
- [ARCHITECTURE_PLAN.md](product-requirement/ARCHITECTURE_PLAN.md) — Modularization plan for the pipeline management scripts.
- [COMPONENT_DESIGN.md](product-requirement/COMPONENT_DESIGN.md) — Component interaction and orchestration data flow design.
- [EXECUTIVE_SUMMARY.md](product-requirement/EXECUTIVE_SUMMARY.md) — Executive overview of the modularized pipeline plan.
- [IMPLEMENTATION_ROADMAP.md](product-requirement/IMPLEMENTATION_ROADMAP.md) — Phased implementation roadmap and milestones.
- [QUICK_REFERENCE.md](product-requirement/QUICK_REFERENCE.md) — Command migration reference and operational patterns.
- [clinical_mlops_prd.md](product-requirement/clinical_mlops_prd.md) — Product requirements document for adverse event prediction.
- [complete_architecture_summary.md](product-requirement/complete_architecture_summary.md) — End-to-end platform architecture summary and access table.
- [feature-store.md](product-requirement/feature-store.md) — Offline (MinIO) and online (Redis) feature store design.
- [mlops_crash_course.md](product-requirement/mlops_crash_course.md) — Healthcare MLOps interview preparation walkthrough.
- [spark_setup_instructions.md](product-requirement/spark_setup_instructions.md) — Spark processor setup, job execution, and validation steps.

## `docs/runbooks/` — Operational runbooks
- [handling_drift.md](runbooks/handling_drift.md) — Model drift response runbook (placeholder).
- [incident_response.md](runbooks/incident_response.md) — Incident response runbook (placeholder).
- [model_retraining.md](runbooks/model_retraining.md) — Model retraining runbook (placeholder).

## `docs/testing/` — Pipeline testing guides
- [LEVEL0-4_TEST_GUIDE.md](testing/LEVEL0-4_TEST_GUIDE.md) — Sequential validation guide for Levels 0 through 4.
- [LEVEL4_MODEL_TRAINING_SERVING.md](testing/LEVEL4_MODEL_TRAINING_SERVING.md) — Level 4 model training and serving test guide.

## `docs/troubleshooting/` — Debugging guides and issue fixes
- [MLFLOW_ENHANCEMENTS.md](troubleshooting/MLFLOW_ENHANCEMENTS.md) — MLflow feature importance, ensemble, cross-validation, and data quality logging enhancements.
- [MLFLOW_HEALTHCHECK_FIX.md](troubleshooting/MLFLOW_HEALTHCHECK_FIX.md) — Fix for `mlflow-server` container health check failures.
- [common-issues.md](troubleshooting/common-issues.md) — Common pipeline issues and solutions.
- [debug-examples.md](troubleshooting/debug-examples.md) — Usage examples for the `--debug-level` diagnostic flags.
- [debug-system.md](troubleshooting/debug-system.md) — Guide to cascading debug levels in `pipeline-manager.sh`.
- [performance-tuning.md](troubleshooting/performance-tuning.md) — Performance tuning guide (placeholder).
