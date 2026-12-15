# Level 7: GitOps and Kubernetes Deployment Guide

## Overview

This guide documents deploying the Clinical Trials MLOps platform (Levels 0-6) to Kubernetes using the manifests, overlays, scripts, ArgoCD applications, Istio resources, and Argo Rollouts configurations in `gitops-deployment/`.

### Application Layers

| Level | Directory | Services |
|-------|-----------|----------|
| 0 | `kubernetes-manifests/infrastructure/` | PostgreSQL (MLflow), Redis, MinIO, Kafka, LocalStack, Secrets |
| 1 | `kubernetes-manifests/data-ingestion/` | Clinical Data Gateway, Kafka producer and consumer |
| 2 | `kubernetes-manifests/data-processing/` | Spark streaming and batch jobs |
| 3 | `kubernetes-manifests/feature-engineering/` | Feature store (PVC and S3 variants) |
| 4 | `kubernetes-manifests/ml-pipeline/` | MLflow, model training, model serving |
| 5 | `kubernetes-manifests/orchestration/` | Airflow and PostgreSQL (Airflow) |
| 6 | `kubernetes-manifests/observability/` | Monitoring service, Prometheus ServiceMonitors |

## Prerequisites

- Docker
- Kubernetes cluster (Kind for local development, or EKS/GKE/AKS)
- `kubectl`
- Helm (optional; `helm-charts/clinical-mlops/` contains chart metadata and values files, while `kubernetes-manifests/` contains full manifests)

## Deployment Steps

### 1. Create a Local Kind Cluster

`kind-cluster/kind-config.yaml` creates a single control-plane cluster named `clinical-mlops` with host port mappings: `80 -> 30080`, `443 -> 30443`, `3000 -> 30300`, `9090 -> 30900`, and `5601 -> 30560`.

```bash
cd gitops-deployment/kind-cluster
./setup-kind.sh
```

To tear down the cluster:

```bash
./destroy-kind.sh
```

### 2. Generate Secrets

Generate secrets before deploying services that reference `secretKeyRef`:

```bash
cd gitops-deployment
./scripts/generate-secrets.sh
```

The base template lives in `kubernetes-manifests/infrastructure/secrets.yaml` (covering MinIO, PostgreSQL, Redis, Kafka, Clinical Gateway, Model Serving, Grafana, TLS, and registry credentials). Airflow secrets live in `kubernetes-manifests/orchestration/airflow-secrets.yaml`.

### 3. Deploy Infrastructure (Level 0)

```bash
cd gitops-deployment
./scripts/deploy-infrastructure.sh
```

### 4. Deploy Application Layers (Levels 1-6)

Deploy all layers at once with `./scripts/deploy-all-layers.sh`, or apply each layer directly:

```bash
kubectl apply -f kubernetes-manifests/data-ingestion/
kubectl apply -f kubernetes-manifests/data-processing/
kubectl apply -f kubernetes-manifests/feature-engineering/
kubectl apply -f kubernetes-manifests/ml-pipeline/
kubectl apply -f kubernetes-manifests/orchestration/
kubectl apply -f kubernetes-manifests/observability/
```

### 5. Deploy Environment Overlays with Kustomize

Three overlays exist under `kubernetes-manifests/overlays/`:

| Overlay | Path | Target Namespace |
|---------|------|------------------|
| Development | `kubernetes-manifests/overlays/development/kustomization.yaml` | `clinical-mlops-dev` |
| Staging | `kubernetes-manifests/overlays/staging/kustomization.yaml` | `clinical-mlops-staging` |
| Production | `kubernetes-manifests/overlays/production/kustomization.yaml` | `clinical-mlops-production` |

```bash
kubectl apply -k kubernetes-manifests/overlays/development
```

## Operational Manifests

Additional cluster manifests live under `kubernetes-manifests/production/`, `kubernetes-manifests/observability/`, `kubernetes-manifests/storage/`, and `security/`.

### Autoscaling (`kubernetes-manifests/production/hpa.yaml`)

Defines 5 HorizontalPodAutoscalers in `clinical-mlops`:
- `clinical-data-gateway-hpa`
- `model-serving-hpa`
- `feature-engineering-hpa`
- `airflow-webserver-hpa`
- `airflow-worker-hpa`

### Pod Disruption Budgets (`kubernetes-manifests/production/pdb.yaml`)

Defines 11 PodDisruptionBudgets: `clinical-data-gateway-pdb`, `model-serving-pdb`, `postgres-mlflow-pdb`, `redis-pdb`, `kafka-pdb`, `mlflow-pdb`, `airflow-webserver-pdb`, `airflow-worker-pdb`, `feature-engineering-pdb`, `prometheus-pdb`, and `grafana-pdb`.

### Quotas, Limits, and Priority Classes (`kubernetes-manifests/production/resource-quotas.yaml`)

- ResourceQuota: `clinical-mlops-quota`
- LimitRange: `pod-limit-range`
- PriorityClasses: `critical-priority`, `high-priority`, `medium-priority`, `low-priority`
- NetworkPolicy: `resource-intensive-workloads`

### Ingress and TLS (`kubernetes-manifests/production/ingress.yaml`)

- cert-manager ClusterIssuer: `letsencrypt-prod`
- 6 Ingress resources under `clinical-mlops.example.com`: `api`, `ml`, `mlflow`, `airflow`, `grafana`, and `prometheus`.

### Backup and Recovery (`kubernetes-manifests/production/backup-restore.yaml`)

- Velero Schedules: `daily-full-backup` (`0 2 * * *`), `hourly-incremental-backup` (`0 * * * *`)
- CronJobs: `postgres-mlflow-backup` (`0 */6 * * *`), `minio-backup` (`0 3 * * *`), `backup-verification` (`0 4 * * 0`)
- Storage and runbook: `postgres-backup-pvc` PVC and `dr-runbook` ConfigMap

### Prometheus ServiceMonitors (`kubernetes-manifests/observability/service-monitors.yaml`)

Defines 9 ServiceMonitors: `clinical-gateway-metrics`, `model-serving-metrics`, `feature-engineering-metrics`, `mlflow-metrics`, `airflow-metrics`, `postgres-metrics`, `redis-metrics`, `kafka-metrics`, and `minio-metrics`.

### Security Configurations (`security/`)

- `security/network-policies/network-policies.yaml`: Default deny and allow rules for namespace traffic
- `security/psp/pod-security-policies.yaml`: Pod security definitions
- `security/snyk-config/snyk-policy.yaml`: Snyk policy
- `security/trivy-config/trivy-config.yaml`: Trivy scanner configuration

## GitOps with ArgoCD

### Install and Access ArgoCD

```bash
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# Retrieve initial admin password (username: admin)
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d

# Forward the ArgoCD server UI
kubectl port-forward svc/argocd-server -n argocd 8080:443
```

### Apply Projects and Applications

`argocd/projects/projects.yaml` defines 3 AppProjects (`clinical-mlops-dev`, `clinical-mlops-staging`, `clinical-mlops-production`) and the `argocd-rbac-cm` ConfigMap. `argocd/applications/` defines 7 Application manifests matching Levels 0-6 (`infrastructure.yaml`, `data-ingestion.yaml`, `data-processing.yaml`, `feature-engineering.yaml`, `ml-pipeline.yaml`, `orchestration.yaml`, `observability.yaml`).

```bash
kubectl apply -f argocd/projects/projects.yaml
kubectl apply -f argocd/applications/
```

Alternatively, run `./scripts/setup-gitops.sh` or `./scripts/setup-complete-gitops.sh`.

## Istio Service Mesh and Argo Rollouts

### Istio Manifests (`istio/`)

- Gateway: `istio/gateway/main-gateway.yaml`
- VirtualServices: `airflow.yaml`, `clinical-gateway.yaml`, `grafana.yaml`, `mlflow.yaml`
- DestinationRules: `clinical-gateway.yaml`, `ml-pipeline.yaml`
- Policies: `istio/policies/authorization-policy.yaml`, `istio/policies/telemetry.yaml`

To enforce strict mTLS in a namespace, apply a `PeerAuthentication` policy with `spec.mtls.mode: STRICT`.

### Rollout Strategies (`argo-rollouts/`)

- Canary: `argo-rollouts/canary-strategies/clinical-gateway-canary.yaml` (shifts traffic through Istio VirtualService `clinical-gateway-vs` at 10% and 50% with pause intervals and analysis checks)
- Blue-Green: `argo-rollouts/blue-green-strategies/clinical-gateway-bluegreen.yaml` and `model-serving-bluegreen.yaml` (`activeService`, `previewService`, `autoPromotionEnabled: false`)
- AnalysisTemplates: `argo-rollouts/analysis-templates/analysis-templates.yaml` (`success-rate`, `latency-check`, `availability-check`, `error-rate`)

### Port-Forward and Inspection Commands

```bash
# Port-forward ArgoCD, Istio Ingress Gateway, and Prometheus
kubectl port-forward svc/argocd-server -n argocd 8080:443
kubectl port-forward svc/istio-ingressgateway -n istio-system 8080:80
kubectl port-forward svc/prometheus -n istio-system 9090:9090

# Inspect Argo Rollouts
kubectl get rollouts -A
kubectl describe rollout clinical-gateway -n data-ingestion

# Inspect Istio routing and mTLS policies
kubectl get virtualservice -A
kubectl get peerauthentication -A
```

## CI/CD Workflows

- Repo root workflow: `../.github/workflows/ci.yml`
- Reference GitOps pipeline manifests: `github-actions/ci-pipeline.yml` and `github-actions/complete-cd-pipeline.yml`

## Local Service Endpoints (Kind)

When using `kind-cluster/kind-config.yaml` port mappings:

| Service | Local URL |
|---------|-----------|
| Ingress HTTP / HTTPS | `http://localhost:30080` / `https://localhost:30443` |
| Grafana | `http://localhost:30300` |
| Prometheus | `http://localhost:30900` |
| OpenSearch Dashboards | `http://localhost:30560` |

## Troubleshooting

### Common Issues

1. **Port conflicts**: Update `extraPortMappings` in `kind-cluster/kind-config.yaml` if ports 30080, 30443, 30300, 30900, or 30560 are in use.
2. **Resource pressure**: Review CPU and memory requests in the target overlay or deployment manifest.
3. **Unbound PVCs**: Verify storage classes (`kubernetes-manifests/storage/storage-classes.yaml`) and persistent volume claims.

### Diagnostic Commands

```bash
kubectl cluster-info
kubectl get nodes
kubectl get pods --all-namespaces
kubectl get svc --all-namespaces
kubectl get pvc --all-namespaces
kubectl get events --all-namespaces --sort-by='.lastTimestamp'
kubectl logs -f deployment/clinical-gateway
```
