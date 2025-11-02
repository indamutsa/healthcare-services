# Runbook: Kubeflow Training Pipeline

**Audience**: ML Engineers, Platform Engineers  
**Scenario**: Launching or troubleshooting Kubeflow training pipelines (Level 4).

## Before You Begin
- Ensure Levels 0-4 are running and Kubeflow namespace is healthy.
- Confirm access to MLflow and MinIO credentials.
- Verify GitOps manifests for pipelines are up to date.

## Launching a Pipeline Run
1. Port-forward Kubeflow Pipelines UI if needed:
   ```bash
   kubectl port-forward svc/ml-pipelines-ui -n kubeflow 8080:80
   ```
2. Start run via UI or CLI with appropriate parameters (dataset version, experiment name, etc.).
3. Monitor run progress from UI or:
   ```bash
   kubectl logs -n kubeflow <pod> -f
   ```

## Monitoring Metrics
- Check MLflow for new run; verify parameters, metrics, and artifacts recorded.
- Confirm DVC dataset hashes are attached as tags.
- Use Prometheus metrics (`kubeflow_pipeline_duration_seconds`) for runtime analysis.

## Troubleshooting
- **Pipeline fails early**: Inspect component logs; verify container image version.
- **MLflow logging missing**: Confirm environment variables (`MLFLOW_TRACKING_URI`, credentials) in pipeline spec.
- **Artifact upload errors**: Verify MinIO bucket permissions and network access.
- **Resource exhaustion**: Adjust pipeline component resource requests/limits via GitOps manifests.

## After Completion
- Review evaluation metrics to decide on promotion.
- Ensure artifacts are accessible at MinIO `mlflow/<run-id>/artifacts/`.
- Trigger serving deployment if acceptance criteria met (see `kserve-model-deployment.md`).

## Escalation
- If pipeline infrastructure errors persist, involve platform team to inspect Kubeflow controller and ArgoCD sync status.
- Document incidents in ticketing system referencing run IDs and component logs.
