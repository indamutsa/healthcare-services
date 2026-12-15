# Level 7: GitOps and Kubernetes Deployment Layer

## Overview

This directory contains Kubernetes manifests, Kustomize overlays, Helm chart definitions, ArgoCD configurations, Istio service mesh manifests, Argo Rollouts strategies, LocalStack setups, and Terraform files for deploying the Clinical Trials MLOps platform (Levels 0-6).

## Tool Stack

### Kubernetes and GitOps
- **Kind**: Local Kubernetes cluster (`kind-cluster/`)
- **Kustomize**: Multi-environment overlays (`kubernetes-manifests/overlays/`)
- **Helm**: Umbrella and layer chart definitions (`helm-charts/clinical-mlops/`)
- **ArgoCD**: Declarative GitOps delivery (`argocd/`)
- **Argo Rollouts**: Canary and blue-green rollout strategies (`argo-rollouts/`)
- **Istio**: Service mesh gateway, routing, and policies (`istio/`)

### Infrastructure, Storage, and Security
- **Terraform**: Infrastructure configuration (`terraform/`, `localstack/terraform/`)
- **MinIO**: S3-compatible object storage for artifacts, logs, features, and backups
- **LocalStack**: Local emulation of non-S3 AWS services (`localstack/`)
- **Snyk and Trivy**: Vulnerability scanning configurations (`security/snyk-config/`, `security/trivy-config/`)
- **Prometheus and Grafana**: Cluster and service metrics via ServiceMonitors (`kubernetes-manifests/observability/service-monitors.yaml`)
- **GitHub Actions**: CI/CD workflow definitions (`github-actions/`, `../.github/workflows/`)

## Directory Layout

```text
gitops-deployment/
|-- README.md
|-- DEPLOYMENT_GUIDE.md
|-- STORAGE_ARCHITECTURE.md
|-- STORAGE_COMPARISON.md
|-- kind-cluster/
|   |-- kind-config.yaml
|   |-- setup-kind.sh
|   `-- destroy-kind.sh
|-- terraform/
|   |-- main.tf
|   |-- variables.tf
|   |-- outputs.tf
|   `-- providers.tf
|-- kubernetes-manifests/
|   |-- infrastructure/          # Level 0: PostgreSQL, Redis, MinIO, Kafka, LocalStack, secrets
|   |-- data-ingestion/          # Level 1: Clinical Data Gateway, Kafka producer/consumer
|   |-- data-processing/         # Level 2: Spark streaming and batch jobs
|   |-- feature-engineering/     # Level 3: Feature store (PVC and S3 variants)
|   |-- ml-pipeline/             # Level 4: MLflow, model training, model serving
|   |-- orchestration/           # Level 5: Airflow and Airflow PostgreSQL
|   |-- observability/           # Level 6: Monitoring service and Prometheus ServiceMonitors
|   |-- production/              # HPA, PDB, resource quotas, ingress, Velero/backup CronJobs
|   |-- storage/                 # StorageClasses, PersistentVolumes, backup CronJob
|   `-- overlays/
|       |-- development/
|       |-- staging/
|       `-- production/
|-- helm-charts/
|   `-- clinical-mlops/          # Umbrella chart with subcharts for Levels 0-6
|-- argocd/
|   |-- applications/            # 7 layer Application manifests
|   `-- projects/
|       `-- projects.yaml        # Dev, staging, production AppProjects and RBAC ConfigMap
|-- argo-rollouts/
|   |-- canary-strategies/       # clinical-gateway-canary.yaml
|   |-- blue-green-strategies/   # clinical-gateway-bluegreen.yaml, model-serving-bluegreen.yaml
|   `-- analysis-templates/      # analysis-templates.yaml
|-- istio/
|   |-- gateway/                 # main-gateway.yaml
|   |-- virtual-services/        # airflow, clinical-gateway, grafana, mlflow
|   |-- destination-rules/       # clinical-gateway, ml-pipeline
|   `-- policies/                # authorization-policy.yaml, telemetry.yaml
|-- github-actions/
|   |-- ci-pipeline.yml
|   `-- complete-cd-pipeline.yml
|-- localstack/
|   |-- LOCALSTACK_INTEGRATION.md
|   |-- docker-compose.yml
|   |-- init-scripts/            # 01-create-resources.sh, setup-services.sh
|   `-- terraform/main.tf
|-- security/
|   |-- network-policies/network-policies.yaml
|   |-- psp/pod-security-policies.yaml
|   |-- snyk-config/snyk-policy.yaml
|   `-- trivy-config/trivy-config.yaml
`-- scripts/
    |-- convert-docker-compose.sh
    |-- deploy-all-layers.sh
    |-- deploy-all-production.sh
    |-- deploy-infrastructure.sh
    |-- generate-secrets.sh
    |-- setup-complete-gitops.sh
    |-- setup-gitops.sh
    `-- setup-minio-storage.sh
```

## Quick Start

### Prerequisites
- Docker
- `kubectl`
- Kind (for local clusters)
- Helm (optional)

### Local Deployment with Kind

```bash
# 1. Create the local Kind cluster (maps host ports 30080, 30443, 30300, 30900, 30560)
./kind-cluster/setup-kind.sh

# 2. Deploy all layers
./scripts/deploy-all-layers.sh

# Or deploy infrastructure and application layers individually:
./scripts/deploy-infrastructure.sh
kubectl apply -f kubernetes-manifests/data-ingestion/
kubectl apply -f kubernetes-manifests/data-processing/
kubectl apply -f kubernetes-manifests/feature-engineering/
kubectl apply -f kubernetes-manifests/ml-pipeline/
kubectl apply -f kubernetes-manifests/orchestration/
kubectl apply -f kubernetes-manifests/observability/
```

### Multi-Environment Kustomize Overlays

```bash
kubectl apply -k kubernetes-manifests/overlays/development
kubectl apply -k kubernetes-manifests/overlays/staging
kubectl apply -k kubernetes-manifests/overlays/production
```

### ArgoCD Setup

```bash
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# Apply RBAC projects and layer applications
kubectl apply -f argocd/projects/projects.yaml
kubectl apply -f argocd/applications/
```

## Deployment Strategies

### Canary Rollout

Configured in `argo-rollouts/canary-strategies/clinical-gateway-canary.yaml` using Istio traffic routing (`clinical-gateway-vs`) with 10% and 50% steps and Prometheus analysis checks:

```bash
kubectl apply -f argo-rollouts/analysis-templates/analysis-templates.yaml
kubectl apply -f argo-rollouts/canary-strategies/clinical-gateway-canary.yaml
```

### Blue-Green Rollout

Configured in `argo-rollouts/blue-green-strategies/clinical-gateway-bluegreen.yaml` and `model-serving-bluegreen.yaml` with `activeService`, `previewService`, and manual promotion (`autoPromotionEnabled: false`):

```bash
kubectl apply -f argo-rollouts/blue-green-strategies/clinical-gateway-bluegreen.yaml
```

## Storage Overview

The manifests split storage between Kubernetes PersistentVolumeClaims (block storage) and MinIO S3 (object storage):

- **Block storage (PVCs, ~50Gi total)**: PostgreSQL for MLflow (10Gi), PostgreSQL for Airflow (10Gi), Redis (5Gi), Kafka (20Gi), Zookeeper (5Gi).
- **Object storage (MinIO S3)**: `mlflow-artifacts`, `model-artifacts`, `airflow-logs`, `feature-store`, `training-data`, `backups`, and `kubernetes-volumes`.

Configure MinIO buckets and deploy the S3-backed manifests:

```bash
./scripts/setup-minio-storage.sh

kubectl apply -f kubernetes-manifests/ml-pipeline/mlflow-s3.yaml
kubectl apply -f kubernetes-manifests/orchestration/airflow-s3-logs.yaml
kubectl apply -f kubernetes-manifests/feature-engineering/feature-store-s3.yaml
kubectl apply -f kubernetes-manifests/ml-pipeline/model-serving-s3.yaml
```

## Documentation

- [Deployment Guide](DEPLOYMENT_GUIDE.md) - Step-by-step deployment, operational manifests, ArgoCD, Istio, and troubleshooting
- [Storage Architecture](STORAGE_ARCHITECTURE.md) - Hybrid PVC and MinIO S3 configuration and backup procedures
- [Storage Comparison](STORAGE_COMPARISON.md) - PVC vs S3 tradeoffs, data flows, and Prometheus alerts
- [LocalStack Integration](localstack/LOCALSTACK_INTEGRATION.md) - Local emulation for non-S3 AWS services
- [Level 0-6 Architecture](../docs/product-requirement/ARCHITECTURE_PLAN.md)
- [Docker Compose Setup](../docker-compose.yml)
- [GitHub Actions Workflows](../.github/workflows/)
