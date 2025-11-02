# Level 7 Platform Engineering Deployment Guide

## Overview

This guide provides comprehensive instructions for deploying the Level 7 Platform Engineering components for the Clinical Trials Service. Level 7 represents the highest level of platform maturity, featuring advanced model serving, progressive delivery, and intelligent automation capabilities.

## Architecture Components

### 🚀 Core Platform Components

1. **KServe Model Serving Platform**
   - Serverless model deployment with Knative Serving
   - Multi-framework runtime support (TensorFlow, PyTorch, XGBoost, Scikit-learn)
   - Auto-scaling and scale-to-zero capabilities
   - Model explainability and drift detection

2. **Knative Serving Infrastructure**
   - Event-driven serverless computing
   - Advanced autoscaling with KPA (Knative Pod Autoscaler)
   - Blue-green and canary deployment strategies
   - Traffic splitting and gradual rollout

3. **Argo Rollouts Progressive Delivery**
   - Model deployment with progressive traffic shifting
   - Performance-based analysis and automated promotion
   - Multi-metric canary analysis (latency, error rate, throughput)
   - Model drift detection and A/B testing

4. **Istio Service Mesh Integration**
   - Advanced traffic management for model services
   - Circuit breaking and retry policies
   - Mutual TLS authentication
   - Observability and distributed tracing

## Prerequisites

### Infrastructure Requirements

- **Kubernetes Cluster**: v1.25+ with Istio v1.19+
- **Storage**: Persistent storage for model artifacts (MinIO/S3)
- **Monitoring**: Prometheus + Grafana for metrics and visualization
- **Network**: Load balancer support for external access
- **Security**: cert-manager for TLS certificate management

### Required Tools

```bash
# CLI Tools
kubectl v1.25+
helm v3.12+
istioctl v1.19+
argocd v2.7+

# Optional but recommended
kustomize v5.0+
kubectx/kubens
```

## Deployment Strategy

### Phase 1: Infrastructure Foundation (Day 0)

#### 1.1 Kubernetes Cluster Preparation

```bash
# Create namespaces
kubectl create namespace kserve-system
kubectl create namespace knative-serving
kubectl create namespace istio-system
kubectl create namespace argocd
kubectl create namespace monitoring

# Label nodes for model serving workloads
kubectl label nodes --all model-serving=true
```

#### 1.2 Istio Service Mesh Installation

```bash
# Install Istio with required components
istioctl install -f - <<EOF
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
metadata:
  namespace: istio-system
spec:
  components:
    pilot:
      k8s:
        env:
          - name: PILOT_ENABLE_WORKLOAD_ENTRY_AUTOREGISTRATION
            value: "true"
    ingressGateways:
    - name: istio-ingressgateway
      enabled: true
    - name: knative-ingressgateway
      enabled: true
      k8s:
        service:
          type: LoadBalancer
        overlays:
        - kind: Service
          name: knative-ingressgateway
          patches:
          - path: spec.ports
            value:
            - name: http2
              port: 80
              targetPort: 8080
            - name: https
              port: 443
              targetPort: 8443
EOF

# Enable sidecar injection for required namespaces
kubectl label namespace kserve-system istio-injection=enabled
kubectl label namespace knative-serving istio-injection=enabled
kubectl label namespace argocd istio-injection=enabled
```

#### 1.3 Monitoring Stack Deployment

```bash
# Deploy Prometheus Operator
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm install prometheus-operator prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  --values - <<EOF
prometheus:
  prometheusSpec:
    serviceMonitorSelectorNilUsesHelmValues: false
    storageSpec:
      volumeClaimTemplate:
        spec:
          storageClassName: standard
          accessModes: ["ReadWriteOnce"]
          resources:
            requests:
              storage: 50Gi
grafana:
  adminPassword: admin123
  service:
    type: LoadBalancer
EOF
```

### Phase 2: KServe Model Serving Platform (Day 1)

#### 2.1 KServe Controller Installation

```bash
# Deploy KServe using Helm
helm repo add kserve https://kserve.github.io/website/charts/
helm repo update

helm install kserve kserve/kserve \
  --namespace kserve-system \
  --values - <<EOF
kserve:
  controller:
    replicaCount: 2
    resources:
      requests:
        cpu: 200m
        memory: 512Mi
      limits:
        cpu: 1000m
        memory: 1Gi
  webhook:
    replicaCount: 1
    resources:
      requests:
        cpu: 100m
        memory: 256Mi
      limits:
        cpu: 500m
        memory: 512Mi

knative:
  serving:
    enabled: true
    version: "1.10.0"
    
storage:
  s3:
    enabled: true
    endpoint: "minio-service.storage.svc.cluster.local:9000"
    bucket: "clinical-models"
    accessKeyId: "minioadmin"
    secretAccessKey: "minioadmin"

istio:
  enabled: true
  namespace: "istio-system"

cert-manager:
  enabled: true
EOF

# Verify KServe installation
kubectl get pods -n kserve-system
kubectl api-resources | grep serving.kserve.io
```

#### 2.2 Webhook Configuration

```bash
# Apply webhook configurations
kubectl apply -f kubernetes-manifests/ml-pipeline/kserve-webhook-validating.yaml
kubectl apply -f kubernetes-manifests/ml-pipeline/kserve-webhook-mutating.yaml

# Create webhook certificates
kubectl apply -f kubernetes-manifests/ml-pipeline/kserve-webhook-certificate.yaml

# Verify webhook readiness
kubectl get validatingwebhookconfigurations | grep kserve
kubectl get mutatingwebhookconfigurations | grep kserve
```

### Phase 3: Knative Serving Infrastructure (Day 2)

#### 3.1 Knative Serving Components

```bash
# Deploy Knative Serving
helm install knative-serving knative-serving/knative-serving \
  --namespace knative-serving \
  --values - <<EOF
knative:
  serving:
    enabled: true
    autoscaler:
      enableScaleToZero: true
      scaleToZeroGracePeriodSeconds: 30

controller:
  replicas: 1
  resources:
    requests:
      cpu: 100m
      memory: 128Mi
    limits:
      cpu: 1000m
      memory: 1Gi

activator:
  replicas: 2
  resources:
    requests:
      cpu: 100m
      memory: 128Mi
    limits:
      cpu: 1000m
      memory: 1Gi

autoscaler:
  replicas: 2
  resources:
    requests:
      cpu: 100m
      memory: 128Mi
    limits:
      cpu: 1000m
      memory: 1Gi

istio:
  enabled: true
EOF

# Apply service definitions and RBAC
kubectl apply -f kubernetes-manifests/ml-pipeline/knative-serving-services.yaml
kubectl apply -f kubernetes-manifests/ml-pipeline/knative-serving-rbac.yaml
```

#### 3.2 Domain and Traffic Configuration

```bash
# Configure domain for Knative services
kubectl patch configmap config-domain -n knative-serving -p '{"data":{"clinical-trials.local":""}}'

# Configure ingress for external access
kubectl apply -f istio/gateway/main-gateway.yaml
```

### Phase 4: Progressive Delivery with Argo Rollouts (Day 3)

#### 4.1 Argo Rollouts Installation

```bash
# Install Argo Rollouts
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update

helm install argo-rollouts argo/argo-rollouts \
  --namespace argocd \
  --create-namespace \
  --values - <<EOF
controller:
  replicas: 1
  resources:
    requests:
      cpu: 100m
      memory: 256Mi
    limits:
      cpu: 1000m
      memory: 1Gi

dashboard:
  enabled: true
  service:
    type: LoadBalancer

installCRDs: true
createRBAC: true
EOF

# Install custom analysis templates and rollout strategies
kubectl apply -f argo-rollouts/analysis-templates/model-analysis-templates.yaml
kubectl apply -f argo-rollouts/canary-strategies/model-serving-canary.yaml
```

#### 4.2 Integration Configuration

```bash
# Create Istio integration for rollouts
kubectl apply -f istio/virtual-services/kserve-integration.yaml
kubectl apply -f istio/destination-rules/kserve-destination-rules.yaml

# Deploy Helm integration templates
helm upgrade --install argo-rollouts-integration \
  ./helm-charts/clinical-mlops/charts/argo-rollouts \
  --namespace argocd \
  --values ./helm-charts/clinical-mlops/charts/argo-rollouts/values.yaml
```

### Phase 5: Model Runtime Deployment (Day 4-5)

#### 5.1 Deploy Model Serving Runtimes

```bash
# Deploy KServe using comprehensive Helm chart
helm upgrade --install kserve-complete \
  ./helm-charts/clinical-mlops/charts/kserve \
  --namespace kserve-system \
  --values ./helm-charts/clinical-mlops/charts/kserve/values.yaml \
  --set storage.s3.accessKeyId="minioadmin" \
  --set storage.s3.secretAccessKey="minioadmin"
```

#### 5.2 Deploy Knative Serving Components

```bash
# Deploy complete Knative serving setup
helm upgrade --install knative-complete \
  ./helm-charts/clinical-mlops/charts/knative-serving \
  --namespace knative-serving \
  --values ./helm-charts/clinical-mlops/charts/knative-serving/values.yaml
```

#### 5.3 Deploy Argo Rollouts Integration

```bash
# Deploy Argo Rollouts with KServe integration
helm upgrade --install argo-complete \
  ./helm-charts/clinical-mlops/charts/argo-rollouts \
  --namespace argocd \
  --values ./helm-charts/clinical-mlops/charts/argo-rollouts/values.yaml
```

## Verification and Testing

### Health Checks

```bash
# Check all component health
kubectl get pods -n kserve-system
kubectl get pods -n knative-serving
kubectl get pods -n argocd

# Verify webhooks are functional
kubectl get validatingwebhookconfigurations kserve-validating-webhook-configuration -o yaml
kubectl get mutatingwebhookconfigurations kserve-mutating-webhook-configuration -o yaml

# Test Istio integration
kubectl get virtualservices -A
kubectl get destinationrules -A
```

### Model Deployment Test

```bash
# Create a test inference service
kubectl apply -f - <<EOF
apiVersion: serving.kserve.io/v1beta1
kind: InferenceService
metadata:
  name: clinical-model-test
  namespace: kserve-system
spec:
  predictor:
    model:
      modelFormat:
        name: sklearn
      storageUri: "s3://clinical-models/test-model/"
    serviceAccountName: kserve-controller
    resources:
      requests:
        cpu: 100m
        memory: 256Mi
      limits:
        cpu: 500m
        memory: 512Mi
EOF

# Wait for deployment
kubectl wait --for=condition=Ready inferenceservice/clinical-model-test -n kserve-system --timeout=300s

# Test the model endpoint
kubectl get inferenceservice clinical-model-test -n kserve-system -o jsonpath='{.status.url}'
```

### Rollout Strategy Test

```bash
# Create a canary rollout
kubectl apply -f - <<EOF
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: model-serving-test-rollout
  namespace: kserve-system
spec:
  replicas: 3
  strategy:
    canary:
      steps:
      - setWeight: 20
      - pause: {duration: 2m}
      - setWeight: 50
      - pause: {duration: 2m}
      canaryService: model-serving-test-canary
      stableService: model-serving-test-stable
      trafficRouting:
        istio:
          virtualService:
            name: model-serving-test-vs
            routes:
            - primary
  selector:
    matchLabels:
      app: model-serving-test
  template:
    metadata:
      labels:
        app: model-serving-test
        version: stable
    spec:
      containers:
      - name: model-container
        image: kserve/sklearnserver:v0.11.0
        ports:
        - containerPort: 8080
          name: http
        env:
        - name: MODEL_NAME
          value: "clinical-model"
EOF

# Monitor rollout progress
kubectl get rollout model-serving-test-rollout -n kserve-system -w
```

## Operations and Maintenance

### Monitoring and Observability

```bash
# Access monitoring dashboards
kubectl port-forward -n monitoring svc/grafana 3000:3000
# Open http://localhost:3000 (admin/admin123)

# View model performance metrics
kubectl port-forward -n monitoring svc/prometheus-operated 9090:9090
# Open http://localhost:9090

# Argo Rollouts dashboard
kubectl port-forward -n argocd svc/argo-rollouts-dashboard 3100:3100
# Open http://localhost:3100
```

### Scaling and Performance

```bash
# Scale KServe controllers
kubectl scale deployment kserve-controller -n kserve-system --replicas=3
kubectl scale deployment kserve-webhook-server -n kserve-system --replicas=2

# Scale Knative components
kubectl scale deployment knative-controller -n knative-serving --replicas=2
kubectl scale deployment knative-activator -n knative-serving --replicas=3

# Configure autoscaling
kubectl patch hpa kserve-controller -n kserve-system -p '{"spec":{"minReplicas":2,"maxReplicas":5}}'
```

### Troubleshooting

```bash
# Common diagnostic commands
kubectl describe inferenceservice <name> -n kserve-system
kubectl logs -n kserve-system deployment/kserve-controller --tail=100
kubectl logs -n knative-serving deployment/knative-controller --tail=100
kubectl logs -n argocd deployment/argo-rollouts --tail=100

# Check webhook issues
kubectl get validatingwebhookconfigurations -o yaml | grep -A5 kserve
kubectl get mutatingwebhookconfigurations -o yaml | grep -A5 kserve

# Debug traffic routing
kubectl exec -it -n istio-system deployment/istio-pilot -- istioctl proxy-config routes
kubectl exec -it -n kserve-system deployment/model-serving-stable -- curl http://localhost:8080/v1/health/live
```

## Security Considerations

### TLS and Authentication

```bash
# Ensure TLS is enabled for all webhooks
kubectl get validatingwebhookconfigurations -o jsonpath='{.items[*].webhooks[*].clientConfig.service.caBundle}'

# Verify mutual TLS between services
kubectl get destinationrules -n kserve-system -o yaml | grep -A5 "mode: ISTIO_MUTUAL"
```

### Network Policies

```bash
# Apply network policies
kubectl apply -f security/network-policies/network-policies.yaml

# Verify network connectivity
kubectl exec -it -n kserve-system deployment/kserve-controller -- nslookup kserve-webhook-server-service.kserve-system
```

## Backup and Recovery

### Critical Component Backups

```bash
# Backup KServe configurations
kubectl get inferenceservices -A -o yaml > backup/inferenceservices-backup.yaml
kubectl get servingruntimes -A -o yaml > backup/servingruntimes-backup.yaml

# Backup Knative configurations
kubectl get services -n knative-serving -o yaml > backup/knative-services-backup.yaml
kubectl get configurations -n knative-serving -o yaml > backup/knative-configurations-backup.yaml

# Backup Argo Rollouts configurations
kubectl get rollouts -A -o yaml > backup/rollouts-backup.yaml
kubectl get analysistemplates -A -o yaml > backup/analysis-templates-backup.yaml
```

## Performance Tuning

### Optimization Recommendations

1. **Model Serving Performance**
   - Configure appropriate resource requests/limits
   - Enable model caching and warm starts
   - Optimize container concurrency settings

2. **Knative Serving Optimization**
   - Adjust autoscaler thresholds based on traffic patterns
   - Configure appropriate scale-to-zero timeouts
   - Enable container-concurrency-based scaling

3. **Istio Performance**
   - Optimize circuit breaker configurations
   - Configure appropriate retry policies
   - Enable request compression for large payloads

## Conclusion

This Level 7 Platform Engineering deployment provides a production-ready, enterprise-grade model serving platform with advanced progressive delivery capabilities. The implementation follows industry best practices for security, scalability, and observability.

For ongoing maintenance and upgrades, regularly review the component documentation and follow the release notes for each technology stack component.

## Support and Contact

- **Documentation**: Check the `/docs/deployment/` directory for detailed guides
- **Troubleshooting**: Refer to `/docs/troubleshooting/` for common issues
- **Community**: Join our platform engineering Slack channel for real-time support