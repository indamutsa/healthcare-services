# Kubeflow Setup Guide

Use this guide to install and configure Kubeflow for Level 4+ workloads.

## Prerequisites
- Kubernetes cluster (v1.27+)
- Kustomize 5+
- `kubectl` configured for the target cluster
- ArgoCD installed and managing GitOps manifests

## Installation Steps
1. **Clone Manifests**
   ```bash
   git clone https://github.com/kubeflow/manifests.git kubeflow-manifests
   cd kubeflow-manifests
   ```
2. **Customize for Platform Needs**
   - Enable `profiles` and `kfserving` components.
   - Configure MLflow backend database connection secrets.
   - Inject Istio destination rules for mTLS compatibility.
3. **Deploy via ArgoCD**
   - Create an ArgoCD Application pointing to the customized manifests.
   - Sync from staging before promoting to production.
4. **Post-Install Checks**
   ```bash
   kubectl get pods -n kubeflow
   kubectl port-forward svc/ml-pipelines-ui -n kubeflow 8080:80
   ```
5. **Integrate with MLflow**
   - Configure `MLFLOW_TRACKING_URI` for pipeline components.
   - Ensure `ml-pipeline` service account has access to MinIO and DVC caches.

## Security Considerations
- Enable OIDC authentication for Kubeflow Pipelines UI.
- Restrict namespace quotas per profile.
- Audit pipeline executions; log metadata to OpenSearch.

Update this guide when Kubeflow versions, manifests, or security requirements change.
