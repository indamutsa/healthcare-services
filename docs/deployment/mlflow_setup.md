# MLflow Setup Guide

MLflow tracks experiments, metrics, and artifacts for Level 4 pipelines. This guide covers configuration for both local and production deployments.

## Local Configuration
1. Start Levels 0 and 4:
   ```bash
   ./pipeline-manager.sh --start --level 4
   ```
2. Access MLflow UI manually at `http://localhost:5000`.
3. Set environment variables for clients:
   ```bash
   export MLFLOW_TRACKING_URI=http://localhost:5000
   export MLFLOW_S3_ENDPOINT_URL=http://localhost:9000
   export AWS_ACCESS_KEY_ID=minioadmin
   export AWS_SECRET_ACCESS_KEY=minioadmin
   ```

## Production Configuration
- Backend store: PostgreSQL database (`mlflow_db`).
- Artifact store: MinIO bucket `mlflow/` with lifecycle policies.
- Authentication: OIDC proxy in front of MLflow UI.
- TLS termination handled by Istio ingress gateway.

## Best Practices
- Tag runs with `level`, `dataset_version` (DVC hash), and `model_version`.
- Use MLflow model registry in combination with GitOps PRs for promotion approvals.
- Enable model signature logging for FastAPI/KServe consumption.

## Housekeeping
- Schedule pruning jobs for stale runs using MLflow's REST API.
- Back up PostgreSQL backend daily and replicate MinIO bucket across regions.

Update this guide when storage locations or authentication models change.
