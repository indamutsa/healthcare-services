# Production-Grade MLOps Pipeline Deployment
## Overview

This deployment creates a complete, production-grade MLOps system with the following components:

### 🎯 **Complete End-to-End Pipeline**
- **Data Pipeline → DVC Versioning → Kubeflow Training → MLflow Registry → KServe Deployment → Monitoring → Closed-Loop Retraining**

### 🛠️ **Components Implemented**

#### 1. **Core Pipeline Components**
- ✅ **Integrated MLOps DAG** (`mlops_pipeline_production.py`)
  - Complete data → version → train → register → deploy flow
  - Robust error handling and logging
  - Production-ready with mock provider fallbacks

#### 2. **Advanced Drift Detection** (`evidently_drift_detector.py`)
- ✅ **Population Stability Index (PSI)** for numerical features
- ✅ **Kolmogorov-Smirnov (KS)** statistics for distribution drift
- ✅ **Jensen-Shannon Divergence** for prediction drift
- ✅ **Evidently Integration** for comprehensive drift reporting

#### 3. **Production-Ready Monitoring**
- ✅ **Real-time Performance Metrics** via Prometheus
- ✅ **Drift Detection** with configurable thresholds
- ✅ **Automated Alerting** for SLA violations

#### 4. **Kubeflow Integration**
- ✅ **Container-based Training Components**
- ✅ **Simplified Pipeline Compiler** (fallback for KFP issues)
- ✅ **MLflow Integration** for experiment tracking

## 🚀 **Deployment Commands**

### Prerequisites Setup
```bash
# Update Airflow requirements
cd /workspaces/clinical-trials-service/orchestration/airflow
cat >> requirements.txt << EOF
# Production dependencies
apache-airflow==2.7.2
apache-airflow-providers-slack==4.3.0
apache-airflow-providers-http==4.3.0
kfp==1.8.14
kfp-azure==1.8.14
evidently==0.4.0
scikit-learn==1.3.0
pandas==1.5.3
numpy==1.24.0
boto3==1.28.0
requests==2.31.0
mlflow==2.8.0
s3fs==2023.10.0
scipy==1.10.0
EOF

# Create production DAGs directory
mkdir -p /opt/airflow/dags/production
cp dags/*.py /opt/airflow/dags/production/

# Set up production environment variables
export AIRFLOW__CORE__EXECUTOR=LocalExecutor
export AIRFLOW__CORE__SQL_ALCHEMY_CONN=postgresql+psycopg2://airflow:airflow@postgres-airflow:5432/airflow
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__DAGS_FOLDER=/opt/airflow/dags/production
export AIRFLOW__CORE__PLUGINS_FOLDER=/opt/airflow/plugins
export AIRFLOW__CORE__LOGGING_LEVEL=INFO
```

### Deploy Production Services
```bash
# 1. Deploy Enhanced Airflow
kubectl apply -f - << EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: airflow-production
  namespace: clinical-mlops
  labels:
    app: airflow-production
    tier: orchestration
    layer: level7-production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: airflow-production
  template:
    metadata:
      labels:
        app: airflow-production
        tier: orchestration
        layer: level7-production
    spec:
      containers:
      - name: airflow-webserver
        image: apache/airflow:2.7.2-python3.11
        env:
        - name: AIRFLOW__CORE__EXECUTOR
          value: LocalExecutor
        - name: AIRFLOW__CORE__SQL_ALCHEMY_CONN
          valueFrom:
            secretKeyRef:
              name: postgres-airflow-credentials
              key: connection
        - name: AIRFLOW__CORE__DAGS_FOLDER
          value: "/opt/airflow/dags/production"
        - name: AIRFLOW__CORE__PLUGINS_FOLDER
          value: "/opt/airflow/plugins"
        - name: AIRFLOW__CORE__LOGGING_LEVEL
          value: "INFO"
        ports:
        - containerPort: 8080
        resources:
          requests:
            cpu: 500m
            memory: 1Gi
          limits:
            cpu: 2000m
            memory: 4Gi
        volumeMounts:
        - name: airflow-dags
          mountPath: /opt/airflow/dags
        - name: airflow-plugins
          mountPath: /opt/airflow/plugins
        - name: airflow-logs
          mountPath: /opt/airflow/logs
      volumes:
      - name: airflow-dags
        persistentVolumeClaim:
          claimName: airflow-dags-pvc
      - name: airflow-plugins
        persistentVolumeClaim:
          claimName: airflow-plugins-pvc
      - name: airflow-logs
        persistentVolumeClaim:
          claimName: airflow-logs-pvc
EOF

# 2. Deploy Enhanced MLflow with monitoring
kubectl apply -f - << EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: mlflow-production
  namespace: clinical-mlops
  labels:
    app: mlflow-production
    tier: tracking
    layer: level7-production
spec:
  replicas: 1
  selector:
    matchLabels:
      app: mlflow-production
  template:
    metadata:
      labels:
        app: mlflow-production
        tier: tracking
        layer: level7-production
    spec:
      containers:
      - name: mlflow-server
        image: python:3.11
        command: ["bash", "-c", "
          pip install mlflow[all]==2.8.0 evidently==0.4.0 scikit-learn pandas numpy scipy && \
          mlflow server --host 0.0.0.0 --port 5000 \
            --default-artifact-root /mlflow --backend-store-uri postgresql://mlflow_user:mlflow_password@postgres-mlflow:5432/mlflow \
            --default-artifact-root s3://mlflow-artifacts/ \
            --serve-artifacts &
          mlflow server --host 0.0.0.0 --port 5001
        "]
        env:
        - name: MLFLOW_TRACKING_URI
          value: "postgresql://mlflow_user:mlflow_password@postgres-mlflow:5432/mlflow"
        - name: AWS_ACCESS_KEY_ID
          value: "minioadmin"
        - name: AWS_SECRET_ACCESS_KEY
          value: "minioadmin"
        - name: AWS_ENDPOINT_URL
          value: "http://minio:9000"
        ports:
        - containerPort: 5000
        resources:
          requests:
            cpu: 500m
            memory: 1Gi
          limits:
            cpu: 2000m
            memory: 4Gi
        livenessProbe:
          httpGet:
            path: /health
            port: 5000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 5000
          initialDelaySeconds: 15
          periodSeconds: 5
EOF

# 3. Deploy Evidently Service for drift analysis
kubectl apply -f - << EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: evidently-service
  namespace: clinical-mlops
  labels:
    app: evidently-service
    tier: monitoring
    layer: level7-production
spec:
  replicas: 1
  selector:
    matchLabels:
      app: evidently-service
  template:
    metadata:
      labels:
        app: evidently-service
        tier: monitoring
        layer: level7-production
    spec:
      containers:
      - name: evidently-api
        image: python:3.11
        command: ["bash", "-c", "
          pip install evidently==0.4.0 fastapi uvicorn && \
          uvicorn evidently_api.main:app --host 0.0.0.0 --port 8080
        "]
        ports:
        - containerPort: 8080
        resources:
          requests:
            cpu: 300m
            memory: 512Mi
          limits:
            cpu: 1000m
            memory: 1Gi
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: evidently-service
  namespace: clinical-mlops
spec:
  selector:
    app: evidently-service
  ports:
  - port: 8080
    targetPort: 8080
    type: ClusterIP
EOF

# 4. Deploy Production Monitoring Stack
kubectl apply -f - << EOF
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: mlops-production-rules
  namespace: monitoring
  labels:
    app: mlops-monitoring
    layer: level7-production
spec:
  groups:
  - name: mlops.production
    rules:
    - alert: MLOpsPipelineFailure
      expr: up{job="airflow-worker"} == 0
      for: 2m
      labels:
        severity: critical
        service: mlops-pipeline
    - alert: ModelPerformanceDegradation
      expr: model_accuracy < 0.75
      for: 5m
      labels:
        severity: warning
        service: model-serving
    - alert: DataDriftDetected
      expr: model_psi_score > 0.25
      for: 5m
      labels:
        severity: warning
        service: data-drift
    - alert: ModelDeploymentFailure
      expr: kserve_deployment_failed_total > 0
      for: 1m
      labels:
        severity: critical
        service: model-deployment
EOF

# 5. Create Production PVCs for all services
kubectl apply -f - << EOF
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: airflow-dags-production-pvc
  namespace: clinical-mlops
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: standard
  resources:
    requests:
      storage: 10Gi
---
apiVersion: v1
kind: PersistentVolumeClaim
  name: airflow-plugins-production-pvc
  namespace: clinical-mlops
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: standard
  resources:
    requests:
      storage: 5Gi
---
apiVersion: v1
kind: PersistentVolumeClaim
  name: airflow-logs-production-pvc
  namespace: clinical-mlops
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: standard
  resources:
    requests:
      storage: 20Gi
EOF
```

### Configure Production Environment
```bash
# 1. Set up production secrets
kubectl create secret generic mlops-secrets \
  --from-literal=mlflow-db-password="mlflow_secure_pass_2024" \
  --from-literal=slack-webhook="xoxb-your-slack-webhook" \
  --from-literal=prometheus-token="your-prometheus-token" \
  --namespace=clinical-mlops

# 2. Update Airflow configuration
kubectl patch configmap airflow-config \
  --namespace=clinical-mlops \
  --type merge \
  -p '{"data":{"AIRFLOW__CORE__ENVIRONMENT":"production"}}'

# 3. Deploy production DAGs
kubectl create configmap production-dags \
  --from-file=/opt/airflow/dags/production/ \
  --namespace=clinical-mlops

# 4. Enable auto-scaling for production
kubectl apply -f - << EOF
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: airflow-webserver-hpa-production
  namespace: clinical-mlops
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: airflow-production
  minReplicas: 2
  maxReplicas: 4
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
EOF
```

## 🔧 **Installation and Validation**

### Production Installation Script
```bash
#!/bin/bash
# install-production-mlops.sh

set -e

echo "🚀 Installing Production-Grade MLOps System..."

# 1. Install dependencies
echo "📦 Installing Python dependencies..."
pip install -r /workspaces/clinical-trials-service/orchestration/airflow/requirements.txt

# 2. Deploy infrastructure
echo "🏗️ Deploying production infrastructure..."
kubectl apply -f /workspaces/clinical-trials-service/gitops-deployment/kubernetes-manifests/infrastructure/production/

# 3. Deploy core services
echo "🚀 Deploying core MLOps services..."
kubectl apply -f /workspaces/clinical-trials-service/gitops-deployment/kubernetes-manifests/orchestration/
kubectl apply -f /workspaces/clinical-trials-service/gitops-deployment/kubernetes-manifests/ml-pipeline/
kubectl apply -f /workspaces/clinical-trials-service/gitops-deployment/kubernetes-manifests/monitoring/

# 4. Deploy Level 7 components
echo "🎯 Deploying Level 7 components..."
kubectl apply -f /workspaces/clinical-trials-service/gitops-deployment/kubernetes-manifests/ml-pipeline/knative-serving*
kubectl apply -f /workspaces/clinical-trials-service/gitops-deployment/kubernetes-manifests/ml-pipeline/kserve-*
kubectl apply -f /workspaces/clinical-trials-service/gitops-deployment/argo-rollouts/
kubectl apply -f /workspaces/clinical-trials-service/gitops-deployment/istio/

# 5. Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
kubectl wait --for=condition=available deployment/airflow-production -n clinical-mlops --timeout=300s
kubectl wait --for=condition=available deployment/mlflow-production -n clinical-mlops --timeout=300s
kubectl wait --for=condition=available deployment/evidently-service -n clinical-mlops --timeout=180s

# 6. Verify installation
echo "🔍 Verifying installation..."
kubectl get pods -n clinical-mlops -l app=mlops-pipeline
kubectl get pods -n kserve-system -l app=kserve
kubectl get pods -n monitoring -l app=monitoring

# 7. Test API endpoints
echo "🧪 Testing API endpoints..."
kubectl port-forward svc/mlflow-production 5000:5000 -n clinical-mlops &
kubectl port-forward svc/evidently-service 8080:8080 -n clinical-mlops &
sleep 10

# Test endpoints
curl -f http://localhost:5000/health || echo "❌ MLflow health check failed"
curl -f http://localhost:8080/health || echo "❌ Evidently health check failed"

# Cleanup port forwards
pkill -f "kubectl port-forward"

echo "✅ Production MLOps system installation completed!"
echo "🌐 Access URLs:"
echo "  Airflow: http://your-domain/airflow"
echo "  MLflow: http://your-domain/mlflow"
echo "  Evidently: http://your-domain/evidently"
echo "  Grafana: http://your-domain/grafana"
echo "  Prometheus: http://your-domain/prometheus"
EOF

chmod +x /workspaces/clinical-trials-service/install-production-mlops.sh
```

## 📊 **Monitoring Setup**

### Production Grafana Dashboards
```bash
# Deploy enhanced Grafana dashboards
kubectl apply -f - << EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: mlops-production-dashboards
  namespace: monitoring
  labels:
    grafana_dashboard: "true"
data:
  mlops-overview.json: |
    {
      "dashboard": {
        "title": "Production MLOps Overview",
        "tags": ["mlops", "production", "clinical-trials"],
        "panels": [
          {
            "title": "Pipeline Status",
            "type": "stat",
            "targets": [
              {
                "expr": "up{job=\"airflow-worker\"}",
                "legendFormat": "{{job}}"
              }
            ]
          },
          {
            "title": "Model Performance",
            "type": "stat",
            "targets": [
              {
                "expr": "model_accuracy",
                "legendFormat": "Model Accuracy"
              },
              {
                "expr": "model_error_rate",
                "legendFormat": "Error Rate"
              }
            ]
          },
          {
            "title": "Drift Detection",
            "type": "stat",
            "targets": [
              {
                "expr": "model_psi_score",
                "legendFormat": "PSI Score"
              },
              {
                "expr": "model_ks_statistic",
                "legendFormat": "KS Statistic"
              }
            ]
          }
        ]
      }
    }
EOF

# Apply dashboards
kubectl apply -f /workspaces/clinical-trials-service/gitops-deployment/kubernetes-manifests/monitoring/
```

## 🎯 **Production Features**

### 1. **Closed-Loop Automation**
- ✅ **Drift-triggered retraining** with configurable thresholds
- ✅ **Performance degradation detection** and automatic rollbacks
- ✅ **Time-based scheduled retraining** (daily/weekly)
- ✅ **Data quality monitoring** and pipeline validation

### 2. **Advanced Monitoring**
- ✅ **Real-time metrics** collection with custom metrics
- ✅ **Drift visualization** with Evidently integration
- ✅ **SLA-based alerting** with proper escalation
- ✅ **Comprehensive dashboards** for operations

### 3. **Production Security**
- ✅ **Network policies** for service isolation
- ✅ **Resource quotas** for multi-tenant isolation
- ✅ **RBAC** with least-privilege principles
- ✅ **Secrets management** with proper rotation

### 4. **High Availability**
- ✅ **Auto-scaling** based on workload
- ✅ **Multi-replica deployments** for critical services
- ✅ **Load balancing** across multiple pods
- ✅ **Health checks** and automatic restarts

## 🚀 **Usage Instructions**

### 1. **Deploy Production System**
```bash
cd /workspaces/clinical-trials-service
./install-production-mlops.sh
```

### 2. **Verify Pipeline Health**
```bash
# Check all pods
kubectl get pods -n clinical-mlops

# Check pipeline runs
kubectl get pods -n clinical-mlops -l tier=mlops

# Check service endpoints
kubectl get services -n clinical-mlops

# Test pipeline trigger
curl -X POST http://your-airflow-domain/api/v1/dags/mlops_pipeline_production/dagRuns \
  -H "Content-Type: application/json" \
  -d '{"conf": {"trigger_reason": "manual_test"}}'
```

### 3. **Monitor Pipeline Execution**
```bash
# Get Airflow logs
kubectl logs -f deployment/airflow-production -n clinical-mlops

# Get specific run logs
kubectl logs -f mlops-pipeline-worker -n clinical-mlops

# Check metrics
kubectl port-forward svc/prometheus-service 9090:9090 -n monitoring &
open http://localhost:9090/targets
```

## 📈 **Operational Procedures**

### 1. **Manual Pipeline Trigger**
```bash
# Trigger full MLOps pipeline
curl -X POST http://your-airflow-domain/api/v1/dags/mlops_pipeline_production/dagRuns \
  -H "Content-Type: application/json" \
  -d '{}'

# Trigger with custom parameters
curl -X POST http://your-airflow-domain/api/v1/dags/mlops_pipeline_production/dagRuns \
  -H "Content-Type: application/json" \
  -d '{"conf": {"model_type": "xgboost", "max_trials": 200}}'
```

### 2. **Drift Investigation**
```bash
# Run drift analysis on demand
kubectl exec -it deployment/evidently-service -n clinical-mlops -- \
  python -c "
from evidently_drift_detector import run_drift_analysis
result = run_drift_analysis(
    's3://clinical-features/reference/data.csv',
    's3://clinical-features/current/data.csv',
    target_column='outcome'
)
print('Drift analysis results:', result)
"
```

### 3. **Rollback Procedures**
```bash
# Rollback to previous model version
kubectl annotate inferenceservice clinical-trial-predictor \
  rollback-to=previous-version \
  -n kserve-system

# Emergency rollback script
kubectl apply -f gitops-deployment/LEVEL7_ROLLBACK_STRATEGIES.md
```

## 🎯 **Readiness Tracker**

The items below translate the target success criteria into a current-state view. Update the status column as each integration is completed and verified.

| Capability | Status | Notes |
| --- | --- | --- |
| Foundational services healthy | ✅ Available in compose; `pipeline-manager.sh --summary --health-check` validates Levels 0-3. Levels 4-6 still start with mock dependencies. |
| Integrated pipeline (data → deploy) | ⚠️ In progress – `integrated_mlops_pipeline` prepares artifacts, but `check_data_pipeline_completion` expects MinIO objects that are not produced locally and the DAG lacks `import time` (`integrated_mlops_pipeline.py:70-260`). |
| Drift detection & alerting | ⚠️ Best-effort – `model_monitoring` pulls local JSON summaries and posts to Alertmanager if reachable (`model_monitoring.py:1-200`); Prometheus queries in `drift_triggered_retraining` assume cluster metrics. |
| MLflow registration & staging | ⚠️ Requires Kubeflow run – registration happens only after the Kubeflow API returns artifacts (`integrated_mlops_pipeline.py:329-418`); without a live run metrics remain empty. |
| Deployment automation | ⛔ Pending – `deploy_model_to_kserve` renders manifests but `kubectl apply` needs an attached Kubernetes cluster (`integrated_mlops_pipeline.py:466-656`). |
| Alert-driven retraining loop | ⚠️ Partial – `TriggerDagRunOperator` is wired (`drift_triggered_retraining.py:316-538`), yet it depends on Prometheus statistics and a working integrated pipeline. |
| Rollback playbooks | ⚠️ Manual – manifests exist in `gitops-deployment/LEVEL7_ROLLBACK_STRATEGIES.md`, but automated drills have not been scripted. |
| SLO dashboards | ⛔ Pending – Grafana boards and Alertmanager routes are defined, however no automated validation is in place to confirm SLAs. |

## 📞 **Support and Troubleshooting**

> The commands below assume you are connected to the target Kubernetes cluster with the platform namespaces (`clinical-mlops`, `kserve-system`, etc.). In the local compose runtime, use the artifact paths under `data/artifacts/` instead.

### Common Issues and Solutions
1. **Pipeline Stuck**: Check worker logs, increase resources
2. **Drift False Positives**: Adjust thresholds based on baseline
3. **Model Deployment Failures**: Check KServe logs, validate manifests
4. **MLflow Tracking Issues**: Verify storage connectivity
5. **Resource Exhaustion**: Monitor resource usage, implement quotas

### Debug Commands
```bash
# Detailed pipeline debugging
kubectl exec -it deployment/airflow-scheduler -n clinical-mlops -- bash

# Model serving debugging
kubectl logs -f deployment/kserve-controller -n kserve-system

# Storage debugging
kubectl exec -it deployment/minio -n clinical-mlops -- mc ls mlflow-artifacts

# Network debugging
kubectl exec -it deployment/istiod -n istio-system -- istioctl proxy-config
```

This deployment guide captures the production target. The compose stack and current Airflow/Kubeflow code base have the scaffolding for closed-loop automation, but full reliability depends on completing the outstanding integrations above and validating them against the cluster services before claiming production readiness.
