# Documentation

## Architecture and requirements

- [System architecture](architecture/system-overview.md)
- [Clinical trial adverse-event prediction requirements](product-requirement/clinical_mlops_prd.md)
- [Pipeline manager design](product-requirement/ARCHITECTURE_PLAN.md), [component interfaces](product-requirement/COMPONENT_DESIGN.md) and [implementation roadmap](product-requirement/IMPLEMENTATION_ROADMAP.md)
- [Feature store design](product-requirement/feature-store.md) and [MLOps concepts](product-requirement/mlops_crash_course.md)

## Local operation

- [Pipeline manager](manage-pipeline/README.md), [feature and model commands](manage-pipeline/LEVEL_BASED_MANAGEMENT_GUIDE.md), [useful commands](manage-pipeline/useful-commands.md) and [legacy command migration](product-requirement/QUICK_REFERENCE.md)
- [Compose lifecycle](deployment/docker-setup.md) and [Compose inspection](debug-ui/inspect-commands.md)
- [Kafka topic inspection](deployment/kafka.md), [Kafka producer](deployment/process.md) and [Kafka and MinIO UI checks](debug-ui/access-guide.md)
- [Spark setup](product-requirement/spark_setup_instructions.md), [MLflow setup](deployment/mlflow_setup.md) and [Airflow setup](deployment/airflow_setup.md)

## APIs

- [Clinical Data Gateway](api/clinical-gateway-api.md), [Lab Results Processor](api/lab-processor-api.md) and [synthetic REST generator](api/data-generation.md)
- [Clinical RAG API and MCP tools](../applications/clinical-rag/README.md)

## Verification and troubleshooting

- [Levels 0–4 verification](testing/LEVEL0-4_TEST_GUIDE.md) and [model training and serving](testing/LEVEL4_MODEL_TRAINING_SERVING.md)
- [Diagnostic levels](troubleshooting/debug-system.md), [debugging examples](troubleshooting/debug-examples.md) and [common pipeline issues](troubleshooting/common-issues.md)
- [Airflow DAG catalog](../orchestration/AIRFLOW_TASKS_CATALOG.md)

## Kubernetes and archive

- [GitOps and Kubernetes guide](../gitops-deployment/README.md) and [deployment guide](../gitops-deployment/DEPLOYMENT_GUIDE.md)
- [Archived CI workflows](archive/workflows/README.md): deployment and image-build workflows that are not active
