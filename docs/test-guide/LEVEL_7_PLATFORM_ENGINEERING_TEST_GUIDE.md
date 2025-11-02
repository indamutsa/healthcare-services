# Level 7: Platform Engineering Testing Guide

## Table of Contents
- [Overview](#overview)
- [Current Status](#current-status)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Component Testing](#component-testing)
  - [Kind Cluster Setup](#kind-cluster-setup)
  - [Kubernetes Manifests](#kubernetes-manifests)
  - [ArgoCD (GitOps)](#argocd-gitops)
  - [Istio Service Mesh](#istio-service-mesh)
  - [Argo Rollouts](#argo-rollouts)
  - [Knative & KServe](#knative--kserve)
  - [Secrets Management](#secrets-management)
- [Deployment Workflows](#deployment-workflows)
  - [Manual Deployment](#manual-deployment)
  - [GitOps Deployment](#gitops-deployment)
  - [Progressive Delivery](#progressive-delivery)
- [High Availability](#high-availability)
- [Multi-Environment Setup](#multi-environment-setup)
- [Resource Limits Verification](#resource-limits-verification)
- [Troubleshooting](#troubleshooting)
- [Quick Reference](#quick-reference)

---

## Overview

**Level 7: Platform Engineering** provides the Kubernetes orchestration, GitOps workflows, service mesh, and progressive delivery infrastructure for the Clinical Trials MLOps platform. This level enables production-grade deployment with zero-downtime updates, automated rollbacks, and full observability.

**Key Components**:
- **Kubernetes 1.28+**: Container orchestration platform
- **ArgoCD**: GitOps continuous delivery
- **Istio**: Service mesh with mTLS and traffic management
- **Argo Rollouts**: Progressive delivery (canary, blue-green)
- **Knative**: Serverless workload platform
- **KServe**: ML model serving with autoscaling
- **Kustomize**: Configuration management for multiple environments
- **Helm**: Package management

**Architecture**:
```
GitHub Repository
    ↓
ArgoCD (Pull-based GitOps)
    ↓
Kubernetes Cluster (Kind/Cloud)
    ↓
├─ Infrastructure Namespace
│   ├─ MinIO (S3 storage)
│   ├─ PostgreSQL (databases)
│   ├─ Redis (cache)
│   └─ Kafka (streaming)
├─ Data Ingestion Namespace
│   └─ Clinical Gateway, Lab Processor
├─ Data Processing Namespace
│   └─ Spark Master, Workers
├─ ML Pipeline Namespace
│   └─ MLflow, Model Serving (KServe)
├─ Orchestration Namespace
│   └─ Airflow
└─ Observability Namespace
    └─ Prometheus, Grafana, Alertmanager

Istio Ingress Gateway
    ↓
Service Mesh (mTLS)
    ↓
Progressive Delivery (Argo Rollouts)
```

**Key Features**:
- 46 Kubernetes manifests organized by level
- 7 ArgoCD applications with dependency tracking
- Multi-environment support (dev, staging, production)
- Automated sync with self-healing
- Canary and blue-green deployment strategies
- Service mesh with mTLS and circuit breaking
- Horizontal Pod Autoscaling (HPA)
- PodDisruptionBudgets for HA
- Resource quotas and limits

---

## Current Status

### Platform Components

| Component | Status | Version | Description |
|-----------|--------|---------|-------------|
| Kubernetes | ✅ Ready | 1.28+ | Container orchestration |
| ArgoCD | 📋 Config Ready | 2.9+ | GitOps deployment |
| Istio | 📋 Config Ready | 1.20+ | Service mesh |
| Argo Rollouts | 📋 Config Ready | 1.6+ | Progressive delivery |
| Knative | 🔄 In Progress | 1.10+ | Serverless platform |
| KServe | 🔄 In Progress | 0.11+ | ML serving |
| Kustomize | ✅ Ready | 5.0+ | Config management |
| Helm | 📋 Planned | 3.12+ | Package manager |

### Manifest Status

```bash
# Count manifests by category
find gitops-deployment/kubernetes-manifests -name "*.yaml" | wc -l
# Expected: 46 manifest files

# Check ArgoCD applications
ls gitops-deployment/argocd/applications/
# Expected: 7 application files

# Check environments
ls gitops-deployment/kubernetes-manifests/overlays/
# Expected: development, staging, production
```

### Deployment Readiness

Check if cluster tools are available:
```bash
# Check Kubernetes tools
which kubectl kind helm

# Check versions
kubectl version --client --short 2>/dev/null || echo "kubectl not installed"
kind version 2>/dev/null || echo "kind not installed"
helm version --short 2>/dev/null || echo "helm not installed"
```

---

## Prerequisites

Before testing Level 7, ensure:

1. **Local Development**:
   - Docker Desktop or Docker Engine running
   - kubectl installed (v1.28+)
   - kind installed (v0.20+)
   - helm installed (v3.12+) [optional]
   - At least 8GB RAM, 4 CPU cores, 50GB disk

2. **Cloud Deployment**:
   - Kubernetes cluster (EKS, GKE, AKS, or self-managed)
   - kubectl configured with cluster access
   - Cluster admin permissions
   - Load balancer support

3. **Previous Levels**:
   - Docker images built for all services
   - Container registry access (Docker Hub, ECR, GCR)

Install required tools (macOS):
```bash
# kubectl
brew install kubectl

# kind
brew install kind

# helm
brew install helm

# argocd CLI
brew install argocd

# istioctl
brew install istioctl

# kustomize
brew install kustomize
```

Install required tools (Linux):
```bash
# kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x kubectl && sudo mv kubectl /usr/local/bin/

# kind
curl -Lo ./kind https://kind.sigs.k8s.io/dl/v0.20.0/kind-linux-amd64
chmod +x kind && sudo mv kind /usr/local/bin/

# helm
curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

# argocd CLI
curl -sSL -o argocd https://github.com/argoproj/argo-cd/releases/latest/download/argocd-linux-amd64
chmod +x argocd && sudo mv argocd /usr/local/bin/
```

Verify prerequisites:
```bash
# Check Docker
docker info

# Check disk space
df -h | grep -E "/$|/var"
# Need: >50GB free

# Check memory
free -h
# Need: >8GB available
```

---

## Quick Start

### Local Development with Kind

#### 1. Create Kind Cluster
```bash
# Navigate to Kind cluster directory
cd gitops-deployment/kind-cluster

# Create cluster
./setup-kind.sh

# Expected output:
# ✅ Kind cluster setup complete!
# Cluster Name: clinical-mlops
# Kubernetes Version: v1.28.x
# Nodes: 4 (1 control plane + 3 workers)

# Verify cluster
kubectl cluster-info
kubectl get nodes

# Expected: 4 nodes in Ready state
```

#### 2. Install ArgoCD
```bash
# Create ArgoCD namespace
kubectl create namespace argocd

# Install ArgoCD
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# Wait for ArgoCD to be ready
kubectl wait --for=condition=available --timeout=300s \
  deployment/argocd-server -n argocd

# Get ArgoCD admin password
ARGOCD_PASSWORD=$(kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath="{.data.password}" | base64 -d)
echo "ArgoCD Admin Password: $ARGOCD_PASSWORD"

# Port forward to access UI
kubectl port-forward svc/argocd-server -n argocd 8080:443 &

# Login via CLI
argocd login localhost:8080 --username admin --password $ARGOCD_PASSWORD --insecure

# Access UI
open https://localhost:8080
# Login: admin / $ARGOCD_PASSWORD
```

#### 3. Deploy Infrastructure
```bash
# Generate secrets
cd ../../scripts
./generate-secrets.sh

# Apply secrets to cluster
kubectl apply -f /tmp/kubernetes-secrets.yaml

# Option A: Manual deployment
kubectl apply -k ../gitops-deployment/kubernetes-manifests/overlays/development

# Option B: GitOps deployment (recommended)
kubectl apply -f ../gitops-deployment/argocd/applications/

# Check ArgoCD applications
argocd app list

# Sync applications
argocd app sync infrastructure
argocd app sync data-ingestion
argocd app sync data-processing
argocd app sync ml-pipeline
argocd app sync orchestration
argocd app sync observability

# Watch sync status
watch kubectl get applications -n argocd
```

#### 4. Verify Deployment
```bash
# Check all namespaces
kubectl get namespaces

# Check pods in each namespace
kubectl get pods -n infrastructure
kubectl get pods -n data-ingestion
kubectl get pods -n data-processing
kubectl get pods -n ml-pipeline
kubectl get pods -n orchestration
kubectl get pods -n observability

# Check services
kubectl get svc --all-namespaces

# Check persistent volumes
kubectl get pv,pvc --all-namespaces
```

#### 5. Access Services
```bash
# Port forward to services
kubectl port-forward -n infrastructure svc/minio 9001:9001 &
kubectl port-forward -n ml-pipeline svc/mlflow 5050:5000 &
kubectl port-forward -n orchestration svc/airflow-webserver 8085:8080 &
kubectl port-forward -n observability svc/grafana 3000:3000 &
kubectl port-forward -n observability svc/prometheus 9090:9090 &

# Access UIs
open http://localhost:9001  # MinIO
open http://localhost:5050  # MLflow
open http://localhost:8085  # Airflow
open http://localhost:3000  # Grafana
open http://localhost:9090  # Prometheus
```

---

## Component Testing

### Kind Cluster Setup

Kind (Kubernetes IN Docker) provides a local Kubernetes cluster for development and testing.

#### 1. Cluster Configuration
```bash
# View Kind cluster config
cat gitops-deployment/kind-cluster/kind-config.yaml

# Key configuration:
# - 1 control plane node
# - 3 worker nodes
# - Port mappings for ingress (80, 443)
# - Extra port mappings for services
```

**kind-config.yaml** features:
```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
- role: control-plane
  kubeadmConfigPatches:
  - |
    kind: InitConfiguration
    nodeRegistration:
      kubeletExtraArgs:
        node-labels: "ingress-ready=true"
  extraPortMappings:
  - containerPort: 80
    hostPort: 30080
    protocol: TCP
  - containerPort: 443
    hostPort: 30443
    protocol: TCP
- role: worker
- role: worker
- role: worker
```

#### 2. Create and Validate Cluster
```bash
# Create cluster
cd gitops-deployment/kind-cluster
./setup-kind.sh

# Check cluster
kubectl cluster-info --context kind-clinical-mlops

# Check nodes
kubectl get nodes -o wide

# Expected output:
# NAME                           STATUS   ROLES           AGE   VERSION
# clinical-mlops-control-plane   Ready    control-plane   2m    v1.28.0
# clinical-mlops-worker          Ready    <none>          2m    v1.28.0
# clinical-mlops-worker2         Ready    <none>          2m    v1.28.0
# clinical-mlops-worker3         Ready    <none>          2m    v1.28.0

# Check components
kubectl get pods -n kube-system

# Check ingress controller
kubectl get pods -n ingress-nginx

# Check metrics server
kubectl get deployment metrics-server -n kube-system
```

#### 3. Test Cluster Networking
```bash
# Test DNS resolution
kubectl run -it --rm debug --image=busybox --restart=Never -- nslookup kubernetes.default

# Test pod-to-pod networking
kubectl run -it --rm debug --image=busybox --restart=Never -- wget -O- http://kubernetes.default

# Check node networking
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.addresses[?(@.type=="InternalIP")].address}{"\n"}{end}'
```

#### 4. Cluster Resources
```bash
# Check available resources
kubectl top nodes

# Check resource allocations
kubectl describe nodes | grep -A 5 "Allocated resources"

# Check storage classes
kubectl get storageclass

# Create test PVC
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: test-pvc
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  storageClassName: standard
EOF

# Verify PVC
kubectl get pvc test-pvc

# Cleanup
kubectl delete pvc test-pvc
```

#### 5. Destroy Cluster
```bash
# When done testing
cd gitops-deployment/kind-cluster
./destroy-kind.sh

# Or manually
kind delete cluster --name clinical-mlops
```

---

### Kubernetes Manifests

Validate and test Kubernetes manifests before deployment.

#### 1. Manifest Structure
```bash
# View manifest organization
tree gitops-deployment/kubernetes-manifests -d -L 2

# Expected structure:
# kubernetes-manifests/
# ├── base/
# │   ├── infrastructure/
# │   ├── data-ingestion/
# │   ├── data-processing/
# │   ├── ml-pipeline/
# │   ├── orchestration/
# │   └── observability/
# └── overlays/
#     ├── development/
#     ├── staging/
#     └── production/

# Count manifests per level
for dir in infrastructure data-ingestion data-processing ml-pipeline orchestration observability; do
  count=$(find gitops-deployment/kubernetes-manifests/$dir -name "*.yaml" 2>/dev/null | wc -l)
  echo "$dir: $count manifests"
done
```

#### 2. Validate Manifest Syntax
```bash
# Validate YAML syntax
for file in $(find gitops-deployment/kubernetes-manifests -name "*.yaml"); do
  echo "Validating $file..."
  kubectl apply --dry-run=client -f "$file" || echo "❌ Failed: $file"
done

# Or use kubeval (if installed)
kubeval gitops-deployment/kubernetes-manifests/**/*.yaml

# Or use kubeconform
kubeconform -summary gitops-deployment/kubernetes-manifests/

# Check for duplicate resource names
grep -r "name:" gitops-deployment/kubernetes-manifests/ | sort | uniq -d
```

#### 3. Kustomize Validation
```bash
# Build and validate development overlay
kubectl kustomize gitops-deployment/kubernetes-manifests/overlays/development > /tmp/dev-manifest.yaml
kubectl apply --dry-run=server -f /tmp/dev-manifest.yaml

# Build staging overlay
kubectl kustomize gitops-deployment/kubernetes-manifests/overlays/staging > /tmp/staging-manifest.yaml

# Build production overlay
kubectl kustomize gitops-deployment/kubernetes-manifests/overlays/production > /tmp/prod-manifest.yaml

# Compare environments
diff /tmp/dev-manifest.yaml /tmp/staging-manifest.yaml
diff /tmp/staging-manifest.yaml /tmp/prod-manifest.yaml
```

#### 4. Resource Limits Check
```bash
# Verify all containers have resource limits
for file in $(find gitops-deployment/kubernetes-manifests -name "*.yaml"); do
  if grep -q "kind: Deployment\|kind: StatefulSet" "$file"; then
    if ! grep -q "limits:" "$file"; then
      echo "⚠️  Missing resource limits: $file"
    fi
    if ! grep -q "ephemeral-storage:" "$file"; then
      echo "⚠️  Missing ephemeral-storage limit: $file"
    fi
  fi
done

# Check specific resource limits
grep -r "ephemeral-storage:" gitops-deployment/kubernetes-manifests/ | wc -l
# Should match number of container definitions
```

#### 5. Security Checks
```bash
# Check for privileged containers
grep -r "privileged: true" gitops-deployment/kubernetes-manifests/
# Should be none or very few

# Check for host network usage
grep -r "hostNetwork: true" gitops-deployment/kubernetes-manifests/
# Should be none

# Check for security contexts
grep -r "securityContext:" gitops-deployment/kubernetes-manifests/ | wc -l

# Check for non-root users
grep -r "runAsUser:" gitops-deployment/kubernetes-manifests/
```

---

### ArgoCD (GitOps)

ArgoCD enables declarative GitOps continuous delivery.

#### 1. ArgoCD Installation
```bash
# Install ArgoCD
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# Wait for deployment
kubectl wait --for=condition=available deployment --all -n argocd --timeout=300s

# Check ArgoCD pods
kubectl get pods -n argocd

# Expected pods:
# - argocd-server
# - argocd-repo-server
# - argocd-application-controller
# - argocd-dex-server
# - argocd-redis
```

#### 2. ArgoCD Configuration
```bash
# Get initial admin password
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo

# Port forward to ArgoCD server
kubectl port-forward svc/argocd-server -n argocd 8080:443 &

# Login via CLI
argocd login localhost:8080 --username admin --insecure

# Change admin password
argocd account update-password

# Add repository (if using private repo)
argocd repo add https://github.com/your-org/clinical-trials-service.git \
  --username <username> \
  --password <token>

# List repositories
argocd repo list
```

#### 3. Deploy ArgoCD Applications
```bash
# Apply all ArgoCD application definitions
kubectl apply -f gitops-deployment/argocd/applications/

# List applications
argocd app list

# Expected applications:
# - infrastructure
# - data-ingestion
# - data-processing
# - feature-engineering
# - ml-pipeline
# - orchestration
# - observability

# Check application status
argocd app get infrastructure

# View application tree
argocd app tree infrastructure
```

#### 4. Sync Applications
```bash
# Sync infrastructure first (has no dependencies)
argocd app sync infrastructure --prune

# Wait for infrastructure to be healthy
argocd app wait infrastructure --health

# Sync remaining applications in order
argocd app sync data-ingestion --prune
argocd app wait data-ingestion --health

argocd app sync data-processing --prune
argocd app wait data-processing --health

argocd app sync feature-engineering --prune
argocd app wait feature-engineering --health

argocd app sync ml-pipeline --prune
argocd app wait ml-pipeline --health

argocd app sync orchestration --prune
argocd app wait orchestration --health

argocd app sync observability --prune
argocd app wait observability --health

# Or sync all at once (respects dependencies)
argocd app sync --all --prune
```

#### 5. Monitor Sync Status
```bash
# Watch all applications
watch argocd app list

# View sync logs
argocd app logs infrastructure --follow

# Check sync history
argocd app history infrastructure

# View application details
argocd app get infrastructure --show-operation

# Check health of all apps
argocd app list -o wide
```

#### 6. ArgoCD Projects
```bash
# Create project for each environment
cat <<EOF | kubectl apply -f -
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: production
  namespace: argocd
spec:
  description: Production environment
  sourceRepos:
  - 'https://github.com/your-org/clinical-trials-service.git'
  destinations:
  - namespace: '*'
    server: https://kubernetes.default.svc
  clusterResourceWhitelist:
  - group: '*'
    kind: '*'
EOF

# List projects
argocd proj list

# Assign application to project
argocd app set infrastructure --project production
```

#### 7. Auto-Sync and Self-Heal
```bash
# Enable auto-sync for an application
argocd app set infrastructure --sync-policy automated

# Enable self-heal (auto-sync + auto-prune)
argocd app set infrastructure --sync-policy automated --self-heal

# Enable auto-prune
argocd app set infrastructure --sync-policy automated --auto-prune

# Check sync policy
argocd app get infrastructure | grep "Sync Policy"
```

#### 8. Rollback
```bash
# View application history
argocd app history infrastructure

# Rollback to previous version
argocd app rollback infrastructure <REVISION>

# Or rollback to specific revision
argocd app rollback infrastructure 5
```

---

### Istio Service Mesh

Istio provides traffic management, security (mTLS), and observability.

#### 1. Install Istio
```bash
# Download Istio
curl -L https://istio.io/downloadIstio | ISTIO_VERSION=1.20.0 sh -
cd istio-1.20.0
export PATH=$PWD/bin:$PATH

# Install Istio with default profile
istioctl install --set profile=default -y

# Verify installation
kubectl get pods -n istio-system

# Expected pods:
# - istiod (Istio control plane)
# - istio-ingressgateway (ingress gateway)

# Enable sidecar injection for namespaces
kubectl label namespace infrastructure istio-injection=enabled
kubectl label namespace data-ingestion istio-injection=enabled
kubectl label namespace data-processing istio-injection=enabled
kubectl label namespace ml-pipeline istio-injection=enabled
kubectl label namespace orchestration istio-injection=enabled
kubectl label namespace observability istio-injection=enabled
```

#### 2. Deploy Istio Gateway
```bash
# Apply Istio gateway configuration
kubectl apply -f gitops-deployment/istio/gateway/

# Check gateway
kubectl get gateway -n istio-system

# Check virtual services
kubectl get virtualservice --all-namespaces

# Test gateway
kubectl get svc istio-ingressgateway -n istio-system
```

#### 3. Configure Virtual Services
```bash
# View virtual service examples
ls gitops-deployment/istio/virtual-services/

# Apply virtual services
kubectl apply -f gitops-deployment/istio/virtual-services/

# Example: MLflow virtual service
cat <<EOF | kubectl apply -f -
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: mlflow
  namespace: ml-pipeline
spec:
  hosts:
  - mlflow.example.com
  gateways:
  - istio-system/clinical-mlops-gateway
  http:
  - route:
    - destination:
        host: mlflow
        port:
          number: 5000
EOF

# Test routing
curl -H "Host: mlflow.example.com" http://<GATEWAY_IP>/
```

#### 4. Configure Destination Rules
```bash
# Apply destination rules (for traffic splitting, circuit breaking)
kubectl apply -f gitops-deployment/istio/destination-rules/

# Example: Model serving with circuit breaking
cat <<EOF | kubectl apply -f -
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: model-serving
  namespace: ml-pipeline
spec:
  host: model-serving
  trafficPolicy:
    connectionPool:
      tcp:
        maxConnections: 100
      http:
        http1MaxPendingRequests: 50
        http2MaxRequests: 100
        maxRequestsPerConnection: 2
    outlierDetection:
      consecutiveErrors: 5
      interval: 30s
      baseEjectionTime: 30s
      maxEjectionPercent: 50
EOF
```

#### 5. Enable mTLS
```bash
# Apply strict mTLS policy
cat <<EOF | kubectl apply -f -
apiVersion: security.istio.io/v1beta1
kind: PeerAuthentication
metadata:
  name: default
  namespace: istio-system
spec:
  mtls:
    mode: STRICT
EOF

# Verify mTLS is enabled
istioctl x describe pod <pod-name> -n ml-pipeline

# Check mTLS status
kubectl get peerauthentication --all-namespaces
```

#### 6. Traffic Management
```bash
# Canary deployment with traffic split
cat <<EOF | kubectl apply -f -
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: model-serving-canary
  namespace: ml-pipeline
spec:
  hosts:
  - model-serving
  http:
  - match:
    - headers:
        canary:
          exact: "true"
    route:
    - destination:
        host: model-serving
        subset: v2
  - route:
    - destination:
        host: model-serving
        subset: v1
      weight: 90
    - destination:
        host: model-serving
        subset: v2
      weight: 10
EOF

# Check traffic distribution
kubectl get virtualservice model-serving-canary -n ml-pipeline -o yaml
```

#### 7. Istio Observability
```bash
# Install Kiali (Istio dashboard)
kubectl apply -f https://raw.githubusercontent.com/istio/istio/release-1.20/samples/addons/kiali.yaml

# Install Jaeger (distributed tracing)
kubectl apply -f https://raw.githubusercontent.com/istio/istio/release-1.20/samples/addons/jaeger.yaml

# Port forward to Kiali
kubectl port-forward -n istio-system svc/kiali 20001:20001 &

# Access Kiali
open http://localhost:20001

# View service graph, traffic flow, and metrics
```

---

### Argo Rollouts

Argo Rollouts enables progressive delivery with canary and blue-green deployments.

#### 1. Install Argo Rollouts
```bash
# Install Argo Rollouts controller
kubectl create namespace argo-rollouts
kubectl apply -n argo-rollouts -f https://github.com/argoproj/argo-rollouts/releases/latest/download/install.yaml

# Verify installation
kubectl get pods -n argo-rollouts

# Install Argo Rollouts kubectl plugin
curl -LO https://github.com/argoproj/argo-rollouts/releases/latest/download/kubectl-argo-rollouts-$(uname -s | tr '[:upper:]' '[:lower:]')-$(uname -m | sed 's/x86_64/amd64/')
chmod +x kubectl-argo-rollouts-*
sudo mv kubectl-argo-rollouts-* /usr/local/bin/kubectl-argo-rollouts

# Verify plugin
kubectl argo rollouts version
```

#### 2. Deploy Canary Rollout
```bash
# Apply canary rollout strategy
kubectl apply -f gitops-deployment/argo-rollouts/canary-strategies/

# Example: Model serving canary
cat <<EOF | kubectl apply -f -
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: model-serving
  namespace: ml-pipeline
spec:
  replicas: 5
  strategy:
    canary:
      steps:
      - setWeight: 10
      - pause: {duration: 5m}
      - setWeight: 25
      - pause: {duration: 5m}
      - setWeight: 50
      - pause: {duration: 5m}
      - setWeight: 75
      - pause: {duration: 5m}
  selector:
    matchLabels:
      app: model-serving
  template:
    metadata:
      labels:
        app: model-serving
    spec:
      containers:
      - name: model-serving
        image: model-serving:v1.0
        ports:
        - containerPort: 8000
        resources:
          limits:
            memory: "768Mi"
            cpu: "800m"
            ephemeral-storage: "1Gi"
          requests:
            memory: "384Mi"
            cpu: "300m"
            ephemeral-storage: "500Mi"
EOF

# View rollout status
kubectl argo rollouts get rollout model-serving -n ml-pipeline --watch
```

#### 3. Trigger Rollout
```bash
# Update image to trigger rollout
kubectl argo rollouts set image model-serving \
  model-serving=model-serving:v2.0 \
  -n ml-pipeline

# Watch rollout progress
kubectl argo rollouts get rollout model-serving -n ml-pipeline --watch

# View rollout history
kubectl argo rollouts history model-serving -n ml-pipeline
```

#### 4. Promote or Abort Rollout
```bash
# Promote to next step
kubectl argo rollouts promote model-serving -n ml-pipeline

# Skip all pauses and fully promote
kubectl argo rollouts promote model-serving --full -n ml-pipeline

# Abort rollout
kubectl argo rollouts abort model-serving -n ml-pipeline

# Rollback to previous version
kubectl argo rollouts undo model-serving -n ml-pipeline
```

#### 5. Blue-Green Deployment
```bash
# Apply blue-green rollout strategy
cat <<EOF | kubectl apply -f -
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: model-serving-bg
  namespace: ml-pipeline
spec:
  replicas: 3
  strategy:
    blueGreen:
      activeService: model-serving-active
      previewService: model-serving-preview
      autoPromotionEnabled: false
      scaleDownDelaySeconds: 30
  selector:
    matchLabels:
      app: model-serving-bg
  template:
    metadata:
      labels:
        app: model-serving-bg
    spec:
      containers:
      - name: model-serving
        image: model-serving:v1.0
        ports:
        - containerPort: 8000
EOF

# Create active and preview services
kubectl apply -f - <<EOF
apiVersion: v1
kind: Service
metadata:
  name: model-serving-active
  namespace: ml-pipeline
spec:
  selector:
    app: model-serving-bg
  ports:
  - port: 8000
    targetPort: 8000
---
apiVersion: v1
kind: Service
metadata:
  name: model-serving-preview
  namespace: ml-pipeline
spec:
  selector:
    app: model-serving-bg
  ports:
  - port: 8000
    targetPort: 8000
EOF

# Update to trigger blue-green
kubectl argo rollouts set image model-serving-bg \
  model-serving=model-serving:v2.0 \
  -n ml-pipeline

# Test preview service
kubectl port-forward -n ml-pipeline svc/model-serving-preview 8001:8000 &
curl http://localhost:8001/health

# Promote when satisfied
kubectl argo rollouts promote model-serving-bg -n ml-pipeline
```

#### 6. Analysis Templates
```bash
# Apply analysis template for automated promotion
kubectl apply -f gitops-deployment/argo-rollouts/analysis-templates/

# Example: Prometheus-based analysis
cat <<EOF | kubectl apply -f -
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: success-rate
  namespace: ml-pipeline
spec:
  metrics:
  - name: success-rate
    interval: 30s
    successCondition: result >= 0.99
    failureLimit: 3
    provider:
      prometheus:
        address: http://prometheus.observability:9090
        query: |
          sum(rate(model_predictions_total{status="success"}[5m])) /
          sum(rate(model_predictions_total[5m]))
EOF

# Reference in rollout
# strategy:
#   canary:
#     analysis:
#       templates:
#       - templateName: success-rate
```

---

### Knative & KServe

Knative provides serverless capabilities, and KServe builds on it for ML model serving.

#### 1. Install Knative Serving
```bash
# Install Knative Serving CRDs
kubectl apply -f https://github.com/knative/serving/releases/download/knative-v1.10.0/serving-crds.yaml

# Install Knative Serving core
kubectl apply -f https://github.com/knative/serving/releases/download/knative-v1.10.0/serving-core.yaml

# Wait for Knative to be ready
kubectl wait --for=condition=Ready pods --all -n knative-serving --timeout=300s

# Install Istio integration for Knative
kubectl apply -f https://github.com/knative/net-istio/releases/download/knative-v1.10.0/net-istio.yaml

# Configure domain (use sslip.io for local testing)
kubectl patch configmap config-domain -n knative-serving \
  --type merge \
  -p '{"data":{"127.0.0.1.sslip.io":""}}'
```

#### 2. Install KServe
```bash
# Install KServe CRDs
kubectl apply -f https://github.com/kserve/kserve/releases/download/v0.11.0/kserve.yaml

# Install KServe runtimes
kubectl apply -f https://github.com/kserve/kserve/releases/download/v0.11.0/kserve-runtimes.yaml

# Wait for KServe controller
kubectl wait --for=condition=Ready pods -l control-plane=kserve-controller-manager -n kserve --timeout=300s

# Check KServe installation
kubectl get pods -n kserve
```

#### 3. Deploy InferenceService
```bash
# Create InferenceService for model serving
cat <<EOF | kubectl apply -f -
apiVersion: serving.kserve.io/v1beta1
kind: InferenceService
metadata:
  name: adverse-event-predictor
  namespace: ml-pipeline
spec:
  predictor:
    minReplicas: 1
    maxReplicas: 10
    scaleTarget: 80
    scaleMetric: concurrency
    containers:
    - name: kserve-container
      image: model-serving:latest
      ports:
      - containerPort: 8000
        protocol: TCP
      env:
      - name: MODEL_NAME
        value: "clinical-risk-model"
      - name: REDIS_HOST
        value: "redis.infrastructure"
      resources:
        limits:
          cpu: "800m"
          memory: "768Mi"
          ephemeral-storage: "1Gi"
        requests:
          cpu: "300m"
          memory: "384Mi"
          ephemeral-storage: "500Mi"
EOF

# Check InferenceService status
kubectl get inferenceservice adverse-event-predictor -n ml-pipeline

# Get service URL
kubectl get inferenceservice adverse-event-predictor -n ml-pipeline -o jsonpath='{.status.url}'

# Check predictor pods
kubectl get pods -n ml-pipeline -l serving.kserve.io/inferenceservice=adverse-event-predictor
```

#### 4. Test InferenceService
```bash
# Get the external URL
SERVICE_URL=$(kubectl get inferenceservice adverse-event-predictor -n ml-pipeline -o jsonpath='{.status.url}')

# Make prediction request
curl -X POST $SERVICE_URL/v1/models/adverse-event-predictor:predict \
  -H "Content-Type: application/json" \
  -d '{
    "instances": [
      {
        "patient_id": "TEST_001",
        "features": {
          "age": 65,
          "systolic_bp": 140,
          "heart_rate": 75
        }
      }
    ]
  }'

# Check autoscaling
watch kubectl get pods -n ml-pipeline -l serving.kserve.io/inferenceservice=adverse-event-predictor
```

#### 5. Custom Transformer
```bash
# Deploy custom transformer for feature fetching
cat <<EOF | kubectl apply -f -
apiVersion: serving.kserve.io/v1beta1
kind: InferenceService
metadata:
  name: adverse-event-predictor-transformer
  namespace: ml-pipeline
spec:
  transformer:
    containers:
    - name: transformer
      image: feature-transformer:latest
      env:
      - name: REDIS_HOST
        value: "redis.infrastructure"
      - name: FEAST_REPO
        value: "s3://clinical-data-features/"
  predictor:
    containers:
    - name: kserve-container
      image: model-serving:latest
      resources:
        limits:
          cpu: "800m"
          memory: "768Mi"
EOF

# Test with patient ID only (transformer fetches features)
curl -X POST $SERVICE_URL/v1/models/adverse-event-predictor:predict \
  -H "Content-Type: application/json" \
  -d '{"instances": [{"patient_id": "PATIENT_12345"}]}'
```

---

### Secrets Management

Securely manage secrets for Kubernetes deployment.

#### 1. Generate Secrets
```bash
# Run secret generation script
cd scripts
./generate-secrets.sh

# This creates:
# - MinIO credentials
# - PostgreSQL passwords
# - Redis passwords
# - Kafka credentials
# - JWT secrets
# - Kubernetes secret manifests

# Output: /tmp/kubernetes-secrets.yaml
```

#### 2. Apply Secrets
```bash
# Apply to cluster
kubectl apply -f /tmp/kubernetes-secrets.yaml

# Verify secrets
kubectl get secrets --all-namespaces | grep -E "minio|postgres|redis|kafka"

# Check specific secret
kubectl describe secret minio-credentials -n infrastructure
```

#### 3. Sealed Secrets (Production)
```bash
# Install Sealed Secrets controller
kubectl apply -f https://github.com/bitnami-labs/sealed-secrets/releases/download/v0.24.0/controller.yaml

# Install kubeseal CLI
brew install kubeseal  # macOS
# or download from: https://github.com/bitnami-labs/sealed-secrets/releases

# Seal a secret
kubectl create secret generic my-secret \
  --from-literal=password=supersecret \
  --dry-run=client -o yaml | \
  kubeseal -o yaml > sealed-secret.yaml

# Commit sealed secret to Git (safe!)
git add sealed-secret.yaml
git commit -m "Add sealed secret"

# Apply sealed secret
kubectl apply -f sealed-secret.yaml

# The controller will decrypt and create the actual secret
```

#### 4. External Secrets Operator
```bash
# Install External Secrets Operator
helm repo add external-secrets https://charts.external-secrets.io
helm install external-secrets \
  external-secrets/external-secrets \
  -n external-secrets-system \
  --create-namespace

# Configure secret store (example: AWS Secrets Manager)
cat <<EOF | kubectl apply -f -
apiVersion: external-secrets.io/v1beta1
kind: SecretStore
metadata:
  name: aws-secrets-manager
  namespace: infrastructure
spec:
  provider:
    aws:
      service: SecretsManager
      region: us-west-2
      auth:
        jwt:
          serviceAccountRef:
            name: external-secrets-sa
EOF

# Create ExternalSecret
cat <<EOF | kubectl apply -f -
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: minio-credentials
  namespace: infrastructure
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: aws-secrets-manager
    kind: SecretStore
  target:
    name: minio-credentials
    creationPolicy: Owner
  data:
  - secretKey: accessKey
    remoteRef:
      key: minio-access-key
  - secretKey: secretKey
    remoteRef:
      key: minio-secret-key
EOF
```

---

## Deployment Workflows

### Manual Deployment

Direct kubectl deployment (good for testing).

```bash
# 1. Generate and apply secrets
cd scripts
./generate-secrets.sh
kubectl apply -f /tmp/kubernetes-secrets.yaml

# 2. Deploy using Kustomize
kubectl apply -k gitops-deployment/kubernetes-manifests/overlays/development

# 3. Wait for pods to be ready
kubectl wait --for=condition=Ready pods --all -n infrastructure --timeout=300s
kubectl wait --for=condition=Ready pods --all -n data-ingestion --timeout=300s
kubectl wait --for=condition=Ready pods --all -n data-processing --timeout=300s
kubectl wait --for=condition=Ready pods --all -n ml-pipeline --timeout=300s

# 4. Verify deployment
kubectl get pods --all-namespaces
kubectl get svc --all-namespaces

# 5. Access services via port-forward
kubectl port-forward -n ml-pipeline svc/mlflow 5050:5000 &
kubectl port-forward -n observability svc/grafana 3000:3000 &
```

### GitOps Deployment

Automated deployment via ArgoCD (recommended for production).

```bash
# 1. Install ArgoCD
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

# 2. Configure ArgoCD
kubectl port-forward svc/argocd-server -n argocd 8080:443 &
ARGOCD_PASSWORD=$(kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d)
argocd login localhost:8080 --username admin --password $ARGOCD_PASSWORD --insecure

# 3. Add repository
argocd repo add https://github.com/your-org/clinical-trials-service.git

# 4. Deploy applications
kubectl apply -f gitops-deployment/argocd/applications/

# 5. Sync applications
argocd app sync infrastructure
argocd app sync data-ingestion
argocd app sync data-processing
argocd app sync ml-pipeline
argocd app sync orchestration
argocd app sync observability

# 6. Watch deployment
watch argocd app list

# 7. Enable auto-sync
argocd app set infrastructure --sync-policy automated --self-heal
argocd app set data-ingestion --sync-policy automated --self-heal
argocd app set data-processing --sync-policy automated --self-heal
argocd app set ml-pipeline --sync-policy automated --self-heal
argocd app set orchestration --sync-policy automated --self-heal
argocd app set observability --sync-policy automated --self-heal
```

### Progressive Delivery

Zero-downtime deployment with canary strategy.

```bash
# 1. Deploy initial version
kubectl apply -f gitops-deployment/argo-rollouts/canary-strategies/model-serving.yaml

# 2. Wait for rollout to complete
kubectl argo rollouts status model-serving -n ml-pipeline

# 3. Update to new version
kubectl argo rollouts set image model-serving \
  model-serving=model-serving:v2.0 \
  -n ml-pipeline

# 4. Watch canary rollout
kubectl argo rollouts get rollout model-serving -n ml-pipeline --watch

# Rollout phases:
# - 10% traffic to v2, 90% to v1 (5 min pause)
# - 25% traffic to v2, 75% to v1 (5 min pause)
# - 50% traffic to v2, 50% to v1 (5 min pause)
# - 75% traffic to v2, 25% to v1 (5 min pause)
# - 100% traffic to v2 (v1 scaled down)

# 5. Monitor metrics during rollout
kubectl port-forward -n observability svc/grafana 3000:3000 &
# Open Grafana → Model Performance dashboard

# 6. If issues detected, abort
kubectl argo rollouts abort model-serving -n ml-pipeline

# 7. If successful, promote
kubectl argo rollouts promote model-serving -n ml-pipeline
```

---

## High Availability

### Horizontal Pod Autoscaling

```bash
# 1. Verify metrics server is running
kubectl get deployment metrics-server -n kube-system

# 2. Create HPA for model serving
cat <<EOF | kubectl apply -f -
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: model-serving-hpa
  namespace: ml-pipeline
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: model-serving
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
      - type: Percent
        value: 50
        periodSeconds: 60
    scaleUp:
      stabilizationWindowSeconds: 60
      policies:
      - type: Percent
        value: 100
        periodSeconds: 30
EOF

# 3. Check HPA status
kubectl get hpa -n ml-pipeline

# 4. Generate load to trigger scaling
kubectl run -n ml-pipeline load-generator \
  --image=busybox \
  --restart=Never \
  --rm -it \
  -- /bin/sh -c "while true; do wget -q -O- http://model-serving:8000/health; done"

# 5. Watch HPA scale up
watch kubectl get hpa model-serving-hpa -n ml-pipeline
```

### PodDisruptionBudgets

```bash
# Ensure minimum pods available during disruptions
cat <<EOF | kubectl apply -f -
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: model-serving-pdb
  namespace: ml-pipeline
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: model-serving
EOF

# Check PDB
kubectl get pdb -n ml-pipeline
```

### Multi-Replica Deployments

```bash
# Set minimum 3 replicas for critical services
kubectl scale deployment mlflow -n ml-pipeline --replicas=3
kubectl scale deployment model-serving -n ml-pipeline --replicas=3
kubectl scale deployment postgres-mlflow -n infrastructure --replicas=3 # Note: requires StatefulSet for data persistence
```

---

## Multi-Environment Setup

### Environment Overlays

```bash
# Development environment
kubectl apply -k gitops-deployment/kubernetes-manifests/overlays/development

# Staging environment
kubectl apply -k gitops-deployment/kubernetes-manifests/overlays/staging

# Production environment
kubectl apply -k gitops-deployment/kubernetes-manifests/overlays/production

# View differences
diff <(kubectl kustomize gitops-deployment/kubernetes-manifests/overlays/development) \
     <(kubectl kustomize gitops-deployment/kubernetes-manifests/overlays/staging)
```

### Environment-Specific Configuration

Each environment can override:
- Replica counts
- Resource limits
- Storage sizes
- Ingress domains
- Secret references
- Feature flags

Example kustomization.yaml:
```yaml
# overlays/production/kustomization.yaml
bases:
- ../../base

patchesStrategicMerge:
- replica-patch.yaml
- resource-patch.yaml

namespace: production

configMapGenerator:
- name: app-config
  literals:
  - ENVIRONMENT=production
  - LOG_LEVEL=info
  - ENABLE_TELEMETRY=true

images:
- name: model-serving
  newTag: v2.0.5
```

---

## Resource Limits Verification

### Kubernetes Resource Limits

```bash
# Check all deployments have resource limits
kubectl get deployments --all-namespaces -o json | \
  jq -r '.items[] | select(.spec.template.spec.containers[].resources.limits == null) | "\(.metadata.namespace)/\(.metadata.name): Missing resource limits"'

# Check for ephemeral-storage limits
kubectl get deployments --all-namespaces -o json | \
  jq -r '.items[] | select(.spec.template.spec.containers[].resources.limits."ephemeral-storage" == null) | "\(.metadata.namespace)/\(.metadata.name): Missing ephemeral-storage limit"'

# View resource limits for specific deployment
kubectl get deployment model-serving -n ml-pipeline -o jsonpath='{.spec.template.spec.containers[0].resources}' | jq .
```

### Resource Quotas

```bash
# Create resource quota for namespace
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: ResourceQuota
metadata:
  name: ml-pipeline-quota
  namespace: ml-pipeline
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    requests.ephemeral-storage: 100Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    limits.ephemeral-storage: 200Gi
    persistentvolumeclaims: "10"
    services.loadbalancers: "2"
EOF

# Check quota usage
kubectl describe resourcequota ml-pipeline-quota -n ml-pipeline
```

### LimitRanges

```bash
# Set default and max limits for containers
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: LimitRange
metadata:
  name: ml-pipeline-limits
  namespace: ml-pipeline
spec:
  limits:
  - max:
      cpu: "2"
      memory: "4Gi"
      ephemeral-storage: "10Gi"
    min:
      cpu: "100m"
      memory: "128Mi"
      ephemeral-storage: "500Mi"
    default:
      cpu: "500m"
      memory: "512Mi"
      ephemeral-storage: "1Gi"
    defaultRequest:
      cpu: "200m"
      memory: "256Mi"
      ephemeral-storage: "500Mi"
    type: Container
EOF

# Check limit range
kubectl describe limitrange ml-pipeline-limits -n ml-pipeline
```

---

## Troubleshooting

### Issue 1: Kind Cluster Won't Start

**Symptoms**:
- Kind cluster creation fails
- Docker errors
- Port conflicts

**Diagnosis**:
```bash
docker ps -a
kind get clusters
docker info
```

**Solutions**:
```bash
# Solution 1: Delete existing cluster
kind delete cluster --name clinical-mlops

# Solution 2: Check Docker is running
docker info

# Solution 3: Free up ports
lsof -ti:30080,30443 | xargs kill -9

# Solution 4: Increase Docker resources
# Docker Desktop → Settings → Resources
# Set: 8GB RAM, 4 CPUs, 50GB disk

# Solution 5: Recreate cluster
cd gitops-deployment/kind-cluster
./destroy-kind.sh
./setup-kind.sh
```

### Issue 2: ArgoCD Applications Not Syncing

**Symptoms**:
- Applications stuck in "OutOfSync" state
- Sync errors
- Resource conflicts

**Diagnosis**:
```bash
argocd app get infrastructure
argocd app logs infrastructure
kubectl get events -n infrastructure --sort-by='.lastTimestamp'
```

**Solutions**:
```bash
# Solution 1: Force sync
argocd app sync infrastructure --force

# Solution 2: Delete and recreate app
argocd app delete infrastructure
kubectl apply -f gitops-deployment/argocd/applications/infrastructure.yaml
argocd app sync infrastructure

# Solution 3: Check for resource conflicts
kubectl get <resource-kind> <resource-name> -n infrastructure -o yaml

# Solution 4: Prune orphaned resources
argocd app sync infrastructure --prune

# Solution 5: Refresh app
argocd app refresh infrastructure
```

### Issue 3: Pods CrashLooping

**Symptoms**:
- Pods in CrashLoopBackOff state
- Restart count increasing
- Services unavailable

**Diagnosis**:
```bash
kubectl get pods -n ml-pipeline
kubectl describe pod <pod-name> -n ml-pipeline
kubectl logs <pod-name> -n ml-pipeline --previous
```

**Solutions**:
```bash
# Solution 1: Check resource limits
kubectl get pod <pod-name> -n ml-pipeline -o jsonpath='{.spec.containers[0].resources}'
# If OOMKilled, increase memory limits

# Solution 2: Check dependencies
kubectl get pods -n infrastructure
# Ensure MinIO, Redis, PostgreSQL are running

# Solution 3: Check secrets
kubectl get secrets -n ml-pipeline
kubectl describe secret <secret-name> -n ml-pipeline

# Solution 4: Check config maps
kubectl get configmaps -n ml-pipeline
kubectl describe configmap <configmap-name> -n ml-pipeline

# Solution 5: Restart pod
kubectl delete pod <pod-name> -n ml-pipeline
```

### Issue 4: Service Not Accessible

**Symptoms**:
- Unable to access service via port-forward
- Connection refused
- Timeout errors

**Diagnosis**:
```bash
kubectl get svc -n ml-pipeline
kubectl get endpoints -n ml-pipeline
kubectl describe svc model-serving -n ml-pipeline
```

**Solutions**:
```bash
# Solution 1: Check service selector matches pod labels
kubectl get svc model-serving -n ml-pipeline -o yaml | grep selector -A3
kubectl get pods -n ml-pipeline -l app=model-serving --show-labels

# Solution 2: Check pod is ready
kubectl get pods -n ml-pipeline -l app=model-serving

# Solution 3: Test from within cluster
kubectl run -n ml-pipeline debug --image=busybox --rm -it -- wget -O- http://model-serving:8000/health

# Solution 4: Check network policies
kubectl get networkpolicies -n ml-pipeline

# Solution 5: Recreate service
kubectl delete svc model-serving -n ml-pipeline
kubectl apply -f gitops-deployment/kubernetes-manifests/ml-pipeline/model-serving-service.yaml
```

### Issue 5: Istio Sidecar Not Injected

**Symptoms**:
- Pods have 1/1 containers instead of 2/2
- No istio-proxy sidecar
- mTLS not working

**Diagnosis**:
```bash
kubectl get pods -n ml-pipeline
kubectl describe pod <pod-name> -n ml-pipeline | grep istio-proxy
kubectl get namespace ml-pipeline -o yaml | grep istio-injection
```

**Solutions**:
```bash
# Solution 1: Enable sidecar injection for namespace
kubectl label namespace ml-pipeline istio-injection=enabled --overwrite

# Solution 2: Restart pods to inject sidecar
kubectl rollout restart deployment -n ml-pipeline

# Solution 3: Check Istio installation
kubectl get pods -n istio-system

# Solution 4: Manually inject sidecar (for testing)
istioctl kube-inject -f deployment.yaml | kubectl apply -f -

# Solution 5: Check injection webhook
kubectl get mutatingwebhookconfigurations | grep istio
```

### Issue 6: HPA Not Scaling

**Symptoms**:
- HPA shows "unknown" for metrics
- Pods not scaling despite high load
- Metrics server errors

**Diagnosis**:
```bash
kubectl get hpa -n ml-pipeline
kubectl describe hpa model-serving-hpa -n ml-pipeline
kubectl top pods -n ml-pipeline
kubectl top nodes
```

**Solutions**:
```bash
# Solution 1: Check metrics server
kubectl get deployment metrics-server -n kube-system
kubectl logs -n kube-system deployment/metrics-server

# Solution 2: Restart metrics server (Kind)
kubectl delete pod -n kube-system -l k8s-app=metrics-server

# Solution 3: Check resource requests are set
kubectl get deployment model-serving -n ml-pipeline -o jsonpath='{.spec.template.spec.containers[0].resources.requests}'
# HPA requires requests to be set

# Solution 4: Manually scale for testing
kubectl scale deployment model-serving -n ml-pipeline --replicas=5

# Solution 5: Check HPA version
kubectl api-versions | grep autoscaling
# Should show autoscaling/v2
```

---

## Quick Reference

### Service URLs

**ArgoCD**:
```
UI: https://localhost:8080 (port-forward)
CLI: argocd login localhost:8080
```

**Kiali** (Istio Dashboard):
```
UI: http://localhost:20001 (port-forward)
```

**Application Services**:
```bash
kubectl port-forward -n infrastructure svc/minio 9001:9001
kubectl port-forward -n ml-pipeline svc/mlflow 5050:5000
kubectl port-forward -n orchestration svc/airflow-webserver 8085:8080
kubectl port-forward -n observability svc/grafana 3000:3000
kubectl port-forward -n observability svc/prometheus 9090:9090
```

### Key Commands

```bash
# Cluster management
kind create cluster --name clinical-mlops --config kind-config.yaml
kind delete cluster --name clinical-mlops
kubectl cluster-info
kubectl get nodes

# Deployment
kubectl apply -k gitops-deployment/kubernetes-manifests/overlays/development
kubectl delete -k gitops-deployment/kubernetes-manifests/overlays/development

# ArgoCD
argocd app list
argocd app sync <app-name>
argocd app get <app-name>
argocd app logs <app-name>

# Monitoring
kubectl get pods --all-namespaces
kubectl get events --all-namespaces --sort-by='.lastTimestamp'
kubectl top nodes
kubectl top pods --all-namespaces

# Logs
kubectl logs <pod-name> -n <namespace> -f
kubectl logs <pod-name> -n <namespace> --previous

# Debugging
kubectl describe pod <pod-name> -n <namespace>
kubectl exec -it <pod-name> -n <namespace> -- /bin/bash
kubectl run debug --image=busybox --rm -it -- /bin/sh

# Argo Rollouts
kubectl argo rollouts get rollout <name> -n <namespace> --watch
kubectl argo rollouts promote <name> -n <namespace>
kubectl argo rollouts abort <name> -n <namespace>
kubectl argo rollouts undo <name> -n <namespace>

# Istio
istioctl version
istioctl proxy-status
istioctl analyze
kubectl get gateway,virtualservice,destinationrule --all-namespaces
```

### Configuration Files

```
gitops-deployment/
├── kind-cluster/
│   ├── setup-kind.sh
│   ├── destroy-kind.sh
│   └── kind-config.yaml
├── kubernetes-manifests/
│   ├── base/
│   │   ├── infrastructure/
│   │   ├── data-ingestion/
│   │   ├── data-processing/
│   │   ├── ml-pipeline/
│   │   ├── orchestration/
│   │   └── observability/
│   └── overlays/
│       ├── development/
│       ├── staging/
│       └── production/
├── argocd/
│   ├── applications/
│   └── projects/
├── argo-rollouts/
│   ├── canary-strategies/
│   ├── blue-green-strategies/
│   └── analysis-templates/
├── istio/
│   ├── gateway/
│   ├── virtual-services/
│   ├── destination-rules/
│   └── policies/
└── helm-charts/
    └── clinical-mlops/
```

### Resource Limits Summary

| Service | CPU Request | CPU Limit | Memory Request | Memory Limit | Ephemeral Storage |
|---------|-------------|-----------|----------------|--------------|-------------------|
| MinIO | 100m | 500m | 256Mi | 512Mi | 1Gi |
| PostgreSQL | 100m | 500m | 256Mi | 512Mi | 1Gi |
| Redis | 50m | 300m | 128Mi | 256Mi | 1Gi |
| Kafka | 500m | 800m | 512Mi | 768Mi | 2Gi |
| Spark Master | 300m | 1000m | 512Mi | 1Gi | 512Mi |
| MLflow | 200m | 500m | 256Mi | 512Mi | 1Gi |
| Model Serving | 300m | 800m | 384Mi | 768Mi | 1Gi |
| Airflow Webserver | 200m | 800m | 256Mi | 768Mi | 1Gi |
| Prometheus | 200m | 500m | 256Mi | 512Mi | 1Gi |
| Grafana | 100m | 500m | 128Mi | 512Mi | 1Gi |

---

## Next Steps

1. **Production Kubernetes Cluster**:
   - Set up managed Kubernetes (EKS, GKE, AKS)
   - Configure external load balancer
   - Set up DNS and TLS certificates
   - Configure external storage (EBS, GCE Persistent Disks)

2. **Advanced GitOps**:
   - Multi-cluster ArgoCD
   - ApplicationSets for templating
   - Progressive delivery with Argo Rollouts
   - Automated image updates with Argo CD Image Updater

3. **Service Mesh Enhancement**:
   - Advanced traffic management (retries, timeouts, circuit breaking)
   - Authorization policies (RBAC)
   - External service entries
   - Multi-cluster mesh

4. **Observability**:
   - Distributed tracing with Jaeger
   - Service graph with Kiali
   - Custom metrics and dashboards
   - Alert routing to PagerDuty/Slack

5. **Security**:
   - Network policies
   - Pod security policies/standards
   - Secret encryption at rest
   - Vulnerability scanning with Trivy
   - RBAC and audit logging

6. **Disaster Recovery**:
   - Velero backup and restore
   - Multi-region replication
   - Database backups
   - Disaster recovery testing

---

**Last Updated**: 2025-01-15
**Version**: 1.0.0
**Maintainer**: MLOps Platform Team
