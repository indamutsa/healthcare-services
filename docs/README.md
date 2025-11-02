# Clinical Trials MLOps Platform - Project Guide

!IMPORTANT: ALWAYS, START BY PLANNING TODO, CHECK THEM OUT AS YOU COMPLETE

**Version**: 3.0 | **Updated**: January 2025
**Status**: Enterprise MLOps Migration In Progress

---

## Vision & Architecture

### Primary Vision
Production-grade, HIPAA-aligned MLOps platform managing clinical trial data lifecycle from ingestion through real-time ML predictions using modular, level-based architecture with **full data lineage**, **automated retraining**, and **progressive delivery**.

### Core Principles
- **Layered Hierarchy**: 8 progressive levels, each depending only on lower levels
- **Immutable Data**: Bronze → Silver → Gold with full lineage tracking via DVC
- **Dual-Store Pattern**: MinIO (offline training) + Redis (online serving)
- **Service Mesh Ready**: Health checks, structured logging, metrics endpoints, mTLS
- **Domain-Driven**: Clear bounded contexts (Ingestion, Processing, Features, ML, Orchestration)
- **GitOps Native**: Declarative infrastructure, ArgoCD automation, version control
- **Progressive Delivery**: Canary rollouts, blue-green deployments, automated rollback
- **Continuous Learning**: Drift detection → automated retraining → validation → deployment

---

## Implementation Status

| Level | Name | Key Services | Status |
|-------|------|--------------|--------|
| **0** | Infrastructure | MinIO, PostgreSQL, Redis, Kafka, Zookeeper, DVC Remote | ✅ Production |
| **1** | Data Ingestion | Kafka, IBM MQ bridge, Clinical Gateway, Lab Processor, DVC Versioning | ✅ Production |
| **2** | Data Processing | Spark (master/workers), streaming/batch jobs, DVC Tracking | ✅ Production |
| **3** | Feature Engineering | Feature service, offline/online stores, sync utilities, DVC Features | ✅ Production |
| **4** | ML Pipeline | MLflow, DVC Lineage, Kubeflow Training, KServe Serving, FastAPI (Fallback) | 🔄 Migration |
| **5** | Orchestration | Airflow, Kubeflow Pipelines, Automated Retraining DAGs | 🔄 Enhancement |
| **6** | Observability | Prometheus, Grafana, EvidentlyAI, Drift Detection, Model Metrics, Alerting | 🔄 Enhancement |
| **7** | Platform | ArgoCD, K8s, Istio, Argo Rollouts, Knative Serving, KServe Controller | ✅ Production (95%) |
| **8** | Security | Metasploit, Burp Suite, OWASP ZAP, Trivy, SonarQube | 📋 Planned |

**Legend**: ✅ Production-Ready | 🔄 Migration/Enhancement In Progress | 📋 Planned

---

## Level Details

### Level 0: Infrastructure
**Storage, messaging, caching, and data versioning foundation**

**Services**:
- MinIO (S3-compatible storage)
- PostgreSQL 15 (metadata for MLflow, Airflow, Kubeflow)
- Redis 7 (cache + online features)
- Kafka 3.6 + Zookeeper (streaming)
- Kafka UI, Redis Insight
- **DVC Remote Storage** (MinIO S3 backend)

**Storage Architecture**:
- MinIO: `bronze/`, `silver/`, `gold/`, `features/`, `mlflow/`, `dvc/` (DVC remote)
- PostgreSQL: `mlflow_db`, `airflow_db`, `kubeflow_db`
- Redis: `features:*`, `predictions:*`, `sessions:*`

**DVC Configuration**:
- Remote: `s3://clinical-mlops/dvc/`
- Cache: Local + remote caching
- Integration: All data layers versioned (bronze, silver, gold, features)

---

### Level 1: Data Ingestion
**Capture clinical data from multiple sources with versioning**

**Services**: Clinical Data Gateway (FastAPI REST API), Lab Results Processor, Kafka producers/consumers, IBM MQ bridge

**Capabilities**:
- JSON validation, topic routing
- Bronze persistence (immutable parquet)
- Dead letter queues, correlation IDs
- **DVC Versioning**: Automatic versioning of bronze data on commit

**API Endpoints** (localhost:8001):
- `POST /api/v1/clinical-data` - Submit clinical data
- `POST /api/v1/lab-results` - Submit lab results
- `GET /health`, `GET /metrics`

**Kafka Topics**: `clinical-events`, `lab-results`, `adverse-events`, `dlq-clinical`, `dlq-lab`

**Data Lineage**: Each bronze batch tracked with DVC commit hash for full reproducibility

---

### Level 2: Data Processing
**Transform Bronze → Silver → Gold with lineage tracking**

**Services**: Spark Master, Spark Workers (scalable), streaming jobs, batch jobs

**Capabilities**:
- Real-time Kafka streaming
- Batch ETL with quality validation
- Deduplication, standardization, aggregation
- Date partitioning, schema evolution
- **DVC Tracking**: Silver/Gold transformations versioned

**Processing**:
- Bronze (raw) → Silver (cleaned, validated, standardized) → Gold (aggregated, analytics-ready)
- Each transformation logged with DVC commit for lineage

**Spark UI**: http://localhost:8080

**Data Quality**: Great Expectations validation at each layer

---

### Level 3: Feature Engineering
**Generate 120+ features for ML with dual-store pattern**

**Services**: Feature Engineering Service, Offline Store (MinIO parquet), Online Store (Redis), comparison/sync utilities

**Feature Categories**:
- Temporal (60+): rolling windows, lag features, trends
- Clinical (40+): vitals, labs, medications, adverse events
- Contextual (20+): sites, demographics, compliance

**Dual-Store**:
- **Offline**: Historical features (parquet, point-in-time correct) for training, DVC versioned
- **Online**: Real-time features (Redis hashes, <5ms latency) for serving

**DVC Integration**:
- Feature datasets versioned on generation
- Point-in-time feature snapshots for reproducibility
- Feature → Model lineage via DVC hash in MLflow

**Commands**:
```bash
./pipeline-manager.sh --compare-stores [DATE] --level 3
./pipeline-manager.sh --query-offline-features [DATE] --level 3
./pipeline-manager.sh --query-online-features [PATIENT_ID] --level 3
```

---

### Level 4: ML Pipeline
**Train, register, serve models with full lineage and modern serving**

**Services**:
- MLflow (tracking + registry)
- **Kubeflow Pipelines** (containerized training orchestration)
- **DVC Integration** (dataset → model lineage)
- **KServe** (production model serving with autoscaling)
- FastAPI Serving (fallback/standby, legacy support)
- Redis prediction cache

**Training Workflow (Kubeflow)**:
1. **Data Loading**: DVC-tracked feature datasets
2. **Preprocessing**: Scaling, validation, feature engineering
3. **Multi-Model Training**: XGBoost, LightGBM, Random Forest, Neural Networks
4. **Evaluation**: ROC-AUC, precision, recall, F1, confusion matrix
5. **MLflow Logging**: Metrics, params, artifacts, DVC commit hash
6. **Registration**: Best model registered with lineage metadata
7. **Promotion**: Staging → Production with approval gates

**Serving Options**:
- **Primary**: KServe InferenceService (Kubernetes-native, autoscaling, canary rollouts)
- **Fallback**: FastAPI Serving (Docker Compose, stable legacy support)

**KServe Features**:
- Autoscaling (HPA with custom metrics)
- Canary deployments via Argo Rollouts
- Custom Transformer (online feature lookup from Redis)
- A/B testing capability
- Model versioning and rollback

**Legacy Serving API** (localhost:8000):
- `POST /v1/predict` - Model inference
- `GET /health`, `GET /ready`, `GET /metrics`, `GET /models`

**KServe Serving**:
- `POST /v1/models/<model-name>:predict` - Inference
- Autoscaling: 1-10 pods based on load
- Latency target: <500ms p95

**Data Lineage**:
- DVC dataset hash → MLflow run → Model version → KServe deployment
- Full reproducibility: dataset + code + model + config

**Caching**: `prediction:{model}:{version}:{patient}:{feature_hash}`, 5min TTL, 70%+ hit rate

---

### Level 5: Orchestration
**Automate workflows with Airflow and Kubeflow**

**Services**:
- Airflow (scheduler, webserver, workers, DAG processors)
- **Kubeflow Pipelines** (ML training orchestration)

**Operational DAGs** (5 DAGs):
1. **Daily Batch Processing** (2 AM): Bronze → Silver → Gold transformations
2. **Feature Sync** (every 15min): Offline → online store sync
3. **Feature Engineering Schedule** (hourly): Automated feature generation with DVC versioning
4. **Data Quality Monitoring** (every 4h): Freshness, schema, anomaly checks
5. **Model Performance Monitoring** (every 2h): Metrics collection and analysis

**Retraining Automation**:
- **Scheduled Retraining** (weekly): Time-based model retraining
- **Alert-Driven Retraining**: Triggered by drift detection or performance degradation
- **Workflow**: Validate alert → DVC snapshot → Trigger Kubeflow → Evaluate → A/B test → Promote → Deploy

**Kubeflow Integration**:
- Airflow triggers Kubeflow training pipelines
- Kubeflow handles containerized training workflow
- Results logged to MLflow with DVC lineage
- Successful models automatically promoted

**Access**: http://localhost:8085 (Airflow), Kubeflow UI on K8s

**Status**: Infrastructure ✅ | DAGs ✅ | Kubeflow Integration 🔄 | Alert-Driven Retraining 🔄

---

### Level 6: Observability
**Monitor models, detect drift, trigger retraining with EvidentlyAI**

**Services**:
- Prometheus (metrics collection)
- Grafana (dashboards)
- **EvidentlyAI Service** (data drift, model drift, data quality monitoring)
- **Drift Detection Service** (statistical tests + EvidentlyAI integration)
- **Model Performance Monitor** (latency, accuracy proxies)
- Alertmanager (alert routing to Slack, PagerDuty)
- OpenSearch + Filebeat (log aggregation)

**EvidentlyAI Integration**:
- **Data Drift**: Feature distribution changes (PSI, KS test, Chi-square)
- **Model Drift**: Prediction performance degradation
- **Data Quality**: Missing values, outliers, schema validation
- **Target Drift**: Label distribution changes (when ground truth available)
- **Custom Metrics**: Business-specific monitoring

**Model-Specific Metrics**:
- `model_inference_duration_seconds` (histogram)
- `model_predictions_total` (counter by class)
- `model_error_rate` (gauge)
- `model_drift_score` (gauge) - KS test, Chi-square, PSI
- `data_quality_score` (gauge)
- `feature_freshness_seconds` (gauge)
- `feature_cache_hit_rate` (gauge)
- **`evidently_data_drift_score`** (gauge) - EvidentlyAI composite drift score
- **`evidently_model_drift_score`** (gauge) - EvidentlyAI model performance drift
- **`evidently_data_quality_score`** (gauge) - EvidentlyAI data quality metrics

**Drift Detection** (Enhanced):
- **Statistical Tests**: Kolmogorov-Smirnov, Chi-square, Population Stability Index (PSI)
- **EvidentlyAI Monitoring**: Comprehensive drift detection with configurable thresholds
- **Baseline**: Training distribution (DVC-tracked dataset + MLflow baseline)
- **Frequency**: Hourly checks on production features and predictions
- **Thresholds**: 
  - Warning (drift_score > 0.1, evidently_score > 0.15)
  - Critical (drift_score > 0.3, evidently_score > 0.25)
- **Action**: Trigger retraining DAG via Alertmanager webhook

**EvidentlyAI Dashboards** (Added to existing 9 dashboards):
1. Clinical MLOps Overview
2. Clinical Data Metrics
3. Data Quality Monitoring
4. Lab Results Processing
5. Model Performance Tracking
6. Prediction Service Metrics
7. KServe Model Performance (latency, throughput, error rate)
8. **EvidentlyAI Drift Detection** (feature distributions, drift scores, alerts) - **NEW**
9. ML Pipeline Health (Kubeflow runs, training success rate)

**Alert Rules** (Enhanced):
- `ModelDriftDetected` (drift_score > 0.1 for 30min) → Warning → Slack
- `CriticalModelDrift` (drift_score > 0.3) → Critical → PagerDuty + Retraining
- `EvidentlyDataDrift` (evidently_data_drift_score > 0.15) → Warning → Slack
- `EvidentlyModelDrift` (evidently_model_drift_score > 0.2) → Critical → PagerDuty
- `ModelLatencyHigh` (p95 > 500ms) → Warning → Slack
- `ModelErrorRateHigh` (>5% for 5min) → Critical → PagerDuty
- `FeatureFreshnessLow` (>6h stale) → Warning → Slack

**Alert Routing**:
- Critical → PagerDuty (on-call engineer) + Airflow retraining trigger
- Warning → Slack (#mlops-alerts)
- Email → ML team distribution list

**EvidentlyAI Configuration**:
```yaml
monitoring:
  evidently:
    service_port: 8085
    metrics_path: /metrics
    checks:
      data_drift:
        enabled: true
        threshold: 0.15
        methods: ["psi", "ks", "chi2"]
      model_drift:
        enabled: true  
        threshold: 0.2
        metrics: ["accuracy", "f1", "precision"]
      data_quality:
        enabled: true
        checks: ["missing_values", "outliers", "range"]
```

**Status**: Prometheus ✅ | Grafana ✅ | EvidentlyAI 🔄 | Drift Detection 🔄 | Alert Routing 🔄 | OpenSearch 🔄

---

### Level 7: Platform Engineering
**Kubernetes-native deployment with GitOps and progressive delivery**

**Services**:
- ArgoCD (GitOps automation)
- Kubernetes 1.28+ (container orchestration)
- Istio (service mesh with mTLS)
- Argo Rollouts (progressive delivery)
- **Knative Serving** (serverless runtime for KServe)
- **KServe Controller** (model serving operator)

**Deployment Architecture**:
- 18 Kubernetes manifests (7 levels of services)
- 3 environments: development, staging, production (Kustomize overlays)
- 7 ArgoCD applications with dependency tracking
- 3 ArgoCD projects with RBAC (dev, staging, prod)

**Service Mesh (Istio)**:
- Gateway with TLS (HTTPS + HTTP)
- VirtualServices for traffic routing (canary, A/B testing)
- DestinationRules (connection pooling, circuit breaking, mTLS)
- Authorization policies (namespace + service-level RBAC)

**Progressive Delivery (Argo Rollouts)**:
- **Canary Strategy**: 10% → 25% → 50% → 75% → 100% (5min pauses)
- **Blue-Green Strategy**: Instant switch with preview service
- **Automated Analysis**: Success rate >99%, latency p95 <500ms, error rate <1%
- **Automatic Rollback**: On metric degradation

**KServe Infrastructure**:
- Knative Serving (v1.10+)
- KServe Controller (v0.11+)
- InferenceServices for each model version
- Custom Transformers for feature lookup
- Integration with Istio for traffic management

**CI/CD Pipeline (GitHub Actions)**:
1. Build images with Trivy security scanning
2. Run linting, validation, testing (CI)
3. Deploy to staging (automated)
4. Deploy to production (manual approval, multiple strategies, smoke tests, rollback capability)

**High Availability**:
- HorizontalPodAutoscaler (CPU, memory, custom metrics)
- PodDisruptionBudgets (max unavailable: 1)
- ResourceQuotas per namespace
- Multi-replica deployments (3+ in production)

**Secrets Management**:
- Kubernetes Secrets (base64-encoded)
- External Secrets Operator support
- Sealed Secrets support
- Generation script (`scripts/generate-secrets.sh`)

**Backup & Restore**:
- Velero integration
- CronJobs for database backups (MinIO: daily, PostgreSQL: hourly)
- 30-day retention

**Local Development**:
- Kind cluster (1 control plane, 3 workers)
- Setup script (`gitops-deployment/kind-cluster/setup-kind.sh`)
- Port mappings for local access

**Status**: K8s Manifests ✅ | ArgoCD ✅ | Istio ✅ | Argo Rollouts ✅ | KServe 🔄 | Helm Charts 🔄 (5% remaining)

---

### Level 8: Security Testing
**Penetration testing, vulnerability management, compliance**

**Services** (Planned):
- Metasploit (penetration testing framework)
- Burp Suite Professional (web application security)
- OWASP ZAP (automated security testing)
- Trivy (container vulnerability scanning) ✅ In CI/CD
- SonarQube (SAST - static application security testing)
- Snyk (dependency vulnerability scanning) ✅ In CI/CD

**Security Scanning** (Current):
- Trivy: Container image scanning in GitHub Actions
- Snyk: Dependency vulnerability scanning
- Bandit: Python SAST
- Safety: Python dependency checker
- Checkov: Infrastructure-as-Code security

**Planned Capabilities**:
- DAST (Dynamic Application Security Testing)
- Penetration testing automation
- Vulnerability management dashboard
- Security incident response automation
- HIPAA compliance validation
- SOC 2 Type II certification preparation

**Compliance**:
- HIPAA Security Rule alignment
- Audit logging (all access, immutable logs)
- Encryption at rest (AES-256) and in transit (TLS 1.3)
- Data retention policies
- Access control (RBAC)

**Status**: Scanning Tools ✅ | Full Suite 📋 | Pen Testing 📋 | Compliance Cert 📋

---

## Data Flow

```
Clinical Sites → REST API → [IBM MQ, Kafka] → Consumers → MinIO Bronze (DVC versioned)
    ↓
    Spark Processing (DVC tracked)
    ↓
    MinIO Silver (DVC versioned) → Feature Engineering (DVC features)
    ↓                                      ↓
    MinIO Gold                    [Offline Store (MinIO), Online Store (Redis)]
                                           ↓                  ↓
                                    Kubeflow Training    KServe Serving
                                    (DVC lineage)        (Autoscaling)
                                           ↓                  ↓
                                    MLflow Registry      Predictions
                                    (with DVC hash)      (with cache)
                                           ↓                  ↓
                                    ArgoCD Deployment    EvidentlyAI Monitoring
                                                              ↓
                                                    Drift Detection & Metrics
                                                              ↓
                                                    Alertmanager (Critical Alerts)
                                                              ↓
                                                    Airflow Retraining DAG (Webhook)
                                                              ↓
                                                    Kubeflow Pipeline (retrain)
                                                              ↓
                                                    Validation → Promote → Deploy
```

**Data Layers with Lineage**:
- **Bronze**: Raw parquet, immutable, indefinite retention, audit trail, DVC versioned
- **Silver**: Cleaned parquet, standardized, 90-day retention, analytics-ready, DVC versioned
- **Gold**: Aggregated parquet, business metrics, 30-day retention, reporting, DVC versioned
- **Features**: Parquet (offline, DVC versioned) + Redis (online), 30-day retention, ML training/serving
- **Models**: MLflow registry with DVC dataset hash, full lineage, version control

**Continuous Learning Loop**:
1. Data ingestion (versioned with DVC)
2. Feature engineering (versioned features)
3. Training via Kubeflow (lineage tracked)
4. Model registered in MLflow (with DVC hash)
5. Deployed via KServe (ArgoCD automation)
6. Monitored for drift by EvidentlyAI (Prometheus metrics)
7. Alert triggered (Alertmanager)
8. Retraining initiated (Airflow DAG)
9. Validation (A/B test)
10. Automatic promotion and deployment

---

## Tech Stack

**Languages**: Python 3.11+, TypeScript/Node.js, Java, Bash
**Backend**: FastAPI, NestJS, SpringBoot
**Infrastructure**: Docker 24+, Docker Compose v2, Kubernetes 1.28+
**Databases**: PostgreSQL 15, Redis 7, MinIO
**Processing**: Spark 3.5, Kafka 3.6, Parquet
**ML Frameworks**: XGBoost, LightGBM, scikit-learn, PyTorch
**MLOps**:
- **Data Versioning**: DVC (Data Version Control)
- **Experiment Tracking**: MLflow
- **Training Orchestration**: Kubeflow Pipelines
- **Model Serving**: KServe (primary), FastAPI (fallback)
- **Hyperparameter Tuning**: Optuna
- **Data Quality**: Great Expectations
- **Model Monitoring**: **EvidentlyAI** (data drift, model drift, data quality)
**Workflow Orchestration**: Airflow 2.8, Kubeflow Pipelines
**Observability**: Prometheus, Grafana, EvidentlyAI, OpenSearch, Filebeat, Jaeger (planned)
**Platform**:
- **GitOps**: ArgoCD
- **Service Mesh**: Istio
- **Progressive Delivery**: Argo Rollouts
- **Serverless**: Knative Serving
- **Model Serving**: KServe
**Security**:
- **Scanning**: Trivy, Snyk, Bandit, Safety, Checkov
- **Planned**: Metasploit, Burp Suite, OWASP ZAP, SonarQube
**Testing**: pytest, Jest, React Testing Library

---

## Enterprise Migration Path (13 Weeks)

### Phase 1: Data Versioning with DVC (Weeks 1-2)
**Goal**: Implement full data lineage
- Install DVC in all containers
- Configure MinIO S3 remote
- Version all data layers (Bronze, Silver, Gold, Features)
- Integrate DVC commit hashes into MLflow
- Automate versioning in Airflow DAGs

**Deliverables**: Dataset → Model lineage operational

---

### Phase 2: Training Modernization with Kubeflow (Weeks 3-5)
**Goal**: Containerized, scalable training
- Deploy Kubeflow Pipelines to K8s
- Convert training code to Kubeflow components (5 components)
- Create pipelines (training, HPO, evaluation)
- Integrate with Airflow (trigger Kubeflow from DAGs)
- Run parallel with legacy training (2-week validation)

**Deliverables**: Kubeflow operational, legacy training as fallback

---

### Phase 3: Serving Modernization with KServe (Weeks 6-8)
**Goal**: Production-grade autoscaling serving
- Deploy KServe + Knative Serving
- Create InferenceServices for models
- Build custom Transformer (feature lookup)
- Gradual traffic migration: 10% → 25% → 50% → 75% → 100%
- Keep FastAPI in standby mode

**Deliverables**: 100% traffic on KServe, FastAPI as fallback

---

### Phase 4: Complete Observability with EvidentlyAI (Weeks 9-10)
**Goal**: Drift detection and enhanced monitoring with EvidentlyAI
- Instrument KServe with Prometheus metrics
- **Deploy EvidentlyAI service** for comprehensive monitoring
- Implement drift detection service (statistical tests + EvidentlyAI)
- Create Grafana dashboards (KServe, drift, ML pipeline, EvidentlyAI)
- Configure Alertmanager routing with EvidentlyAI metrics (Slack, PagerDuty)
- Set up on-call rotation

**Deliverables**: EvidentlyAI operational, drift detection enhanced, alerts configured

---

### Phase 5: Automated Retraining Loop with EvidentlyAI (Weeks 11-12)
**Goal**: Close the continuous learning loop with EvidentlyAI triggers
- Configure Alertmanager webhook to Airflow (EvidentlyAI alerts)
- Enhance retraining DAG (9 tasks: validate → snapshot → train → evaluate → compare → approve → deploy → monitor)
- **Integrate EvidentlyAI drift scores** into retraining triggers
- Implement A/B testing in KServe
- Create automatic rollback on degradation detected by EvidentlyAI
- Build emergency rollback DAG

**Deliverables**: EvidentlyAI-driven retraining operational

---

### Phase 6: Documentation & Validation (Week 13)
**Goal**: Production-ready system
- Update all documentation
- Create 5 operational runbooks
- End-to-end testing in Kind cluster
- Load testing (100+ req/s)
- Team training (3 sessions)

**Deliverables**: Production-ready, team trained

---

## Getting Started

### Prerequisites
- OS: Linux (Ubuntu 22.04+), macOS 13+, Windows WSL2
- Docker 24+, Docker Compose v2
- Python 3.11+
- RAM: 16GB min (32GB recommended)
- Storage: 50GB
- CPU: 4+ cores
- (For K8s deployment) kubectl, helm, kind (local) or cloud K8s cluster

### Quick Start (Docker Compose)
```bash
# Make scripts executable
chmod +x pipeline-manager.sh enhance-terminal.sh alpine-setup.sh

# Start infrastructure only
./pipeline-manager.sh --start --level 0

# Start full ML pipeline (Levels 0-4)
./pipeline-manager.sh --start --level 4

# Health check
./pipeline-manager.sh --health-check --level 4

# View all info
./pipeline-manager.sh -vhso --level 4
```

### Kubernetes Deployment
```bash
# Local development with Kind
cd gitops-deployment/kind-cluster
./setup-kind.sh

# Generate secrets
cd ../scripts
./generate-secrets.sh

# Deploy via kubectl (manual)
kubectl apply -k gitops-deployment/kubernetes-manifests/overlays/development

# Deploy via ArgoCD (GitOps)
kubectl apply -f gitops-deployment/argocd/applications/
```

### Admin Consoles
- MinIO: http://localhost:9001 (minioadmin/minioadmin)
- Kafka UI: http://localhost:8090
- Redis Insight: http://localhost:5540
- Spark: http://localhost:8080
- MLflow: http://localhost:5000
- Airflow: http://localhost:8085 (admin/admin)
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000 (admin/admin)
- **EvidentlyAI Metrics**: http://localhost:8085/metrics
- **EvidentlyAI Health**: http://localhost:8085/health

**Kubernetes Services**:
- Kubeflow Pipelines: `kubectl port-forward -n kubeflow svc/ml-pipeline-ui 8080:80`
- KServe InferenceService: Via Istio Gateway (configured in VirtualServices)
- ArgoCD: `kubectl port-forward -n argocd svc/argocd-server 8080:443`

---

## Pipeline Manager Guide

### Command Structure
```bash
./pipeline-manager.sh [COMMAND] [FLAGS] --level <0-8|all>
```

### Management Commands (Mutually Exclusive)
- `--start` - Start level + dependencies
- `--stop` - Stop level (⚠️ removes volumes)
- `--restart-rebuild` - Rebuild images and restart
- `--clean` - Full cleanup (services, volumes, images)

### Information Flags (Composable)
- `-v, --visualize` - Show architecture diagrams
- `-h, --health-check` - Run health probes
- `-l, --logs` - Tail service logs
- `-o, --open` - Display service URLs
- `-s, --summary` - Show container status
- `-d, --demo-data` - Sample payloads

**Examples**:
```bash
# Combined flags
./pipeline-manager.sh -vhso --level 4

# Rebuild specific level
./pipeline-manager.sh --restart-rebuild --level 3

# Clean everything
./pipeline-manager.sh --clean --level all
```

### Level 3 Feature Store Utilities
```bash
--compare-stores [DATE]           # Compare offline vs online
--query-offline-features [DATE]   # Query parquet features
--query-online-features [ID]      # Query Redis features
--monitor-feature-pipeline [DATE] # End-to-end health check
--inspect-feature-volume [NAME]   # Inspect Docker volumes
```

---

## Testing & Validation

### Quick Validation
```bash
# Health checks
./pipeline-manager.sh --health-check --level 4

# Test ingestion
curl -X POST http://localhost:8001/api/v1/clinical-data \
  -H "Content-Type: application/json" \
  -d '{"patient_id":"TEST_001","site_id":"SITE_001","visit_date":"2025-01-15"}'

# Test legacy model serving
curl http://localhost:8000/health
curl -X POST http://localhost:8000/v1/predict \
  -H "Content-Type: application/json" \
  -d '{"model_name":"clinical-risk-model","patient_id":"TEST_001"}'

# Test KServe (once deployed)
curl -X POST http://kserve-gateway.example.com/v1/models/adverse-event-predictor:predict \
  -H "Content-Type: application/json" \
  -d '{"instances":[{"patient_id":"TEST_001"}]}'

# Test EvidentlyAI integration
curl http://localhost:8085/health
curl http://localhost:8085/metrics | grep evidently_
```

### EvidentlyAI Validation
```bash
# Test EvidentlyAI data drift detection
curl -X POST http://localhost:8085/api/v1/test-drift \
  -H "Content-Type: application/json" \
  -d '{"test_type": "data_drift", "synthetic_drift": true}'

# Validate EvidentlyAI integration with Prometheus
curl http://localhost:9090/api/v1/targets | grep evidentlyai

# Test end-to-end drift detection → retraining
./pipeline-manager.sh --test-drift-retraining --level 6
```

### Performance Benchmarks
- **Ingestion**: 800 msg/s (target: 1000)
- **Processing**: Bronze→Silver <5min, Silver→Gold <30min
- **Features**: Offline <15min, Online <5ms (p99), sync lag <2min
- **Serving (Legacy)**: <100ms (p99 cache-miss), <10ms (p99 cache-hit), 100+ req/s
- **Serving (KServe)**: <500ms (p95), 100+ req/s, autoscaling 1-10 pods
- **Drift Detection**: <30s per hourly check (statistical + EvidentlyAI)
- **EvidentlyAI Processing**: <10s per dataset comparison
- **Retraining Loop**: Alert → Deploy <4 hours

---

## Development Workflow

### Project Structure
```
clinical-trials-service/
├── pipeline-manager.sh          # Main orchestration
├── docker-compose.yml           # Service definitions
├── applications/                # Microservices
│   ├── clinical-data-gateway/  # REST API (FastAPI)
│   ├── lab-results-processor/  # Lab processor
│   ├── feature-engineering/    # Feature pipeline
│   ├── ml-training/            # ML training (legacy)
│   ├── model-serving/          # Serving API (FastAPI, fallback)
│   └── monitoring-service/     # Enhanced with EvidentlyAI
│       ├── evidently-config/   # EvidentlyAI configuration
│       ├── drift-detection/    # Statistical + EvidentlyAI drift
│       └── custom-metrics/     # Business-specific monitoring
├── orchestration/               # Airflow + Kubeflow
│   ├── airflow/dags/           # 5 operational DAGs
│   ├── kubeflow/components/    # 6 training components
│   └── kubeflow/pipelines/     # 4 ML pipelines
├── gitops-deployment/          # Kubernetes & GitOps
│   ├── kubernetes-manifests/   # 18 K8s manifests
│   ├── argocd/                 # 7 applications, 3 projects
│   ├── argo-rollouts/          # Canary + Blue-Green strategies
│   ├── istio/                  # Gateway, VirtualServices, policies
│   ├── helm-charts/            # Helm templates (in progress)
│   └── kind-cluster/           # Local K8s setup
├── monitoring/                 # Observability
│   ├── prometheus/             # Metrics, alerts
│   ├── grafana/dashboards/     # 9 dashboards (incl. EvidentlyAI)
│   └── opensearch/             # Log aggregation
├── scripts/                    # Utilities
├── docs/                       # Documentation
│   ├── architecture/           # System architecture
│   ├── runbooks/               # Operational guides
│   ├── testing/                # Test guides
│   └── deployment/             # Migration guides
├── config/                     # Service configs
└── tests/                      # Test suites
```

### Code Standards
**Python**: PEP 8, ruff (linter), black (formatter), mypy (types), Google-style docstrings
**TypeScript**: ESLint, Prettier, strict mode
**Docker**: Multi-stage builds, HEALTHCHECK directive, security scanning
**Bash**: ShellCheck, `set -euo pipefail`
**Kubernetes**: yamllint, kubeval, kubeconform

### Git Workflow
**Branches**: `feature/`, `fix/`, `docs/`, `refactor/`, `test/`
**Commits**: Conventional Commits (`feat:`, `fix:`, `docs:`, etc.)
**Example**: `feat(evidentlyai): Add data drift detection with EvidentlyAI`

### Development Cycle
```bash
# Start level
./pipeline-manager.sh --start --level 3

# Make changes in applications/

# Rebuild
./pipeline-manager.sh --restart-rebuild --level 3

# Check health/logs
./pipeline-manager.sh -hl --level 3
```

### HIPAA Compliance
- Never log patient identifiers (use correlation IDs)
- Audit all data access (timestamp, user, action, resource)
- TLS 1.3 for external communication
- Encrypt sensitive data at rest (AES-256)
- Implement RBAC for API endpoints
- Follow retention policies (Bronze: indefinite, Silver: 90d, Gold: 30d)
- Data versioning with DVC ensures reproducibility for audits
- Immutable logs with OpenSearch

---

## Troubleshooting

### Common Issues

**Services Won't Start**:
```bash
# Check port conflicts
netstat -tuln | grep -E ':(9001|5432|6379|9092|8080)'
# Kill conflicting processes
sudo lsof -ti :9000 | xargs sudo kill -9
# Clean Docker
docker system prune -a --volumes
```

**Data Not Flowing**:
```bash
# Check Kafka topics
docker compose exec kafka kafka-topics --list --bootstrap-server localhost:9092
# Check consumer lag
docker compose exec kafka kafka-consumer-groups --describe --group clinical-consumers --bootstrap-server localhost:9092
# Restart Spark
docker compose restart spark-master spark-worker-1
```

**Feature Store Inconsistencies**:
```bash
# Compare stores
./pipeline-manager.sh --compare-stores $(date +%Y-%m-%d) --level 3
# Manual sync
docker compose exec feature-engineering python sync_stores.py --date $(date +%Y-%m-%d)
# Clear and resync
docker compose exec redis redis-cli FLUSHDB && docker compose restart feature-engineering
```

**Model Serving Errors**:
```bash
# Check legacy FastAPI health
curl http://localhost:8000/health && curl http://localhost:8000/ready
# View logs
docker compose logs model-serving

# Check KServe (Kubernetes)
kubectl get inferenceservice -n clinical-mlops
kubectl describe inferenceservice adverse-event-predictor -n clinical-mlops
kubectl logs -n clinical-mlops -l serving.kserve.io/inferenceservice=adverse-event-predictor
```

**DVC Issues**:
```bash
# Check DVC status
dvc status
# Pull latest data version
dvc pull
# Push new version
dvc add data/features && dvc push && git add data/features.dvc && git commit -m "Update features"
# View lineage
dvc dag
```

**Kubeflow Pipeline Failures**:
```bash
# Check pipeline runs
kubectl get pipelineruns -n kubeflow
# View logs
kubectl logs -n kubeflow <pipeline-pod-name>
# Retry pipeline
# Via Kubeflow UI or CLI
```

**EvidentlyAI Service Issues**:
```bash
# Check EvidentlyAI service
docker compose logs evidentlyai-service

# Test EvidentlyAI endpoints
curl http://localhost:8085/health
curl http://localhost:8085/metrics

# Check EvidentlyAI metrics in Prometheus
curl http://localhost:9090/api/v1/query?query=evidently_data_drift_score

# Restart EvidentlyAI service
docker compose restart evidentlyai-service
```

**Drift Detection Not Triggering**:
```bash
# Check EvidentlyAI drift scores
curl http://localhost:8085/api/v1/drift-scores

# Verify Alertmanager webhook configuration
docker compose exec alertmanager amtool config show

# Test Airflow webhook endpoint
curl -X POST http://localhost:8085/api/v1/airflow/trigger -H "Content-Type: application/json" -d '{"dag_id": "retraining_dag"}'

# Check EvidentlyAI baseline data
docker compose exec evidentlyai-service python check_baseline.py
```

### Debugging Tools
```bash
# Bash into container
docker compose exec <service> bash

# Test connectivity
docker compose exec <service> ping <other-service>

# Query PostgreSQL
docker compose exec postgres psql -U mlflow -d mlflow_db -c "SELECT * FROM experiments;"

# Browse Redis
docker compose exec redis redis-cli KEYS "feature:*"

# List MinIO objects
docker compose exec minio mc ls local/bronze/

# Check Kubernetes resources
kubectl get all -n clinical-mlops
kubectl describe pod <pod-name> -n clinical-mlops
kubectl logs <pod-name> -n clinical-mlops -f
```

---

## Roadmap

### Current Sprint (Weeks 1-2)
**Phase 1: DVC Data Versioning**
- Install DVC in all containers
- Configure MinIO S3 remote
- Version Bronze/Silver/Gold/Features data
- Integrate DVC commit hashes into MLflow
- Automate versioning in Airflow DAGs

### Near-Term (Weeks 3-8)
**Phase 2-3: Kubeflow + KServe Migration**
- Deploy Kubeflow Pipelines (Weeks 3-5)
- Migrate training to Kubeflow components
- Deploy KServe + Knative Serving (Weeks 6-8)
- Create InferenceServices and Transformers
- Gradual traffic migration to KServe

### Mid-Term (Weeks 9-12)
**Phase 4-5: Observability + Automation with EvidentlyAI**
- Implement drift detection service with EvidentlyAI (Weeks 9-10)
- Enhanced Prometheus metrics and Grafana dashboards
- Configure Alertmanager routing with EvidentlyAI metrics
- Alert-driven retraining automation with EvidentlyAI (Weeks 11-12)
- A/B testing and automatic rollback

### Completion (Week 13)
**Phase 6: Validation & Training**
- Documentation updates
- Operational runbooks
- End-to-end testing
- Team training sessions

### Long-Term (Beyond Week 13)

**Level 6 - Observability Completion** (2 weeks):
- Complete OpenSearch + Filebeat deployment
- Distributed tracing with Jaeger
- SLO/SLI definitions
- Advanced anomaly detection with EvidentlyAI

**Level 7 - Platform Finalization** (1 week):
- Complete Helm chart templates
- Multi-region deployment setup
- Disaster recovery automation

**Level 8 - Security Testing** (4 weeks):
- Deploy Metasploit + Burp Suite
- Integrate OWASP ZAP, SonarQube
- Create penetration testing scenarios
- Vulnerability management dashboard
- HIPAA compliance certification
- SOC 2 Type II preparation

**Advanced Features** (6-12 months):
- Federated learning across trial sites
- Online learning pipelines (continuous model updates)
- Model explainability (SHAP/LIME) in production
- Data profiling dashboards
- Feature caching optimization
- Pre-commit hooks for all repos
- Development containers (devcontainer.json)

---

## Useful Commands

### Docker Compose
```bash
docker compose up -d                          # Start services
docker compose --profile data-ingestion up -d # Start specific profile
docker compose ps                             # List containers
docker compose logs -f <service>              # Tail logs
docker compose restart <service>              # Restart
docker compose down [-v]                      # Stop [and remove volumes]
docker compose scale spark-worker=3           # Scale service
```

### Kafka
```bash
# Inside kafka container
kafka-topics --list --bootstrap-server localhost:9092
kafka-topics --describe --topic <topic> --bootstrap-server localhost:9092
kafka-console-consumer --bootstrap-server localhost:9092 --topic <topic> --from-beginning
kafka-consumer-groups --describe --group <group> --bootstrap-server localhost:9092
```

### Redis
```bash
# Inside redis-cli
PING                                # Test connection
SCAN 0 MATCH feature:* COUNT 100    # Scan keys
HGETALL <key>                       # Get hash
TTL <key>                           # Get TTL
DBSIZE                              # Count keys
INFO                                # Server info
```

### PostgreSQL
```bash
# Inside psql
\l          # List databases
\c <db>     # Connect to database
\dt         # List tables
\d <table>  # Describe table
```

### MinIO
```bash
# Using mc (MinIO Client)
mc ls local/bronze/                      # List objects
mc cp file local/bronze/                 # Upload
mc cp local/bronze/file /path/           # Download
```

### Spark
```bash
spark-submit --master spark://spark-master:7077 script.py
pyspark                                  # PySpark shell
spark-sql -e "SELECT * FROM table;"      # Spark SQL
```

### MLflow
```bash
mlflow ui --backend-store-uri postgresql://mlflow:mlflow@localhost:5432/mlflow_db
mlflow models serve -m "models:/my-model/production" -p 5001
```

### Airflow
```bash
airflow dags list                                    # List DAGs
airflow dags trigger <dag-id>                        # Trigger DAG
airflow dags pause/unpause <dag-id>                  # Pause/unpause
airflow tasks test <dag-id> <task-id> <exec-date>   # Test task
```

### DVC
```bash
dvc init                            # Initialize DVC repo
dvc remote add -d storage s3://clinical-mlops/dvc/  # Add remote
dvc add data/features               # Track data
dvc push                            # Push to remote
dvc pull                            # Pull from remote
dvc status                          # Check status
dvc dag                             # View pipeline DAG
dvc metrics show                    # Show metrics
```

### EvidentlyAI Commands
```bash
# Check EvidentlyAI service status
docker compose ps evidentlyai-service

# View EvidentlyAI logs
docker compose logs -f evidentlyai-service

# Test EvidentlyAI drift detection
curl -X POST http://localhost:8085/api/v1/check-drift \
  -H "Content-Type: application/json" \
  -d '{"reference_data": "2024-01-01", "current_data": "2024-01-15"}'

# Get EvidentlyAI metrics
curl http://localhost:8085/metrics | grep evidently_

# Check EvidentlyAI configuration
docker compose exec evidentlyai-service python show_config.py
```

### Enhanced Monitoring Commands
```bash
# Check all drift metrics (statistical + EvidentlyAI)
curl http://localhost:9090/api/v1/query?query=%7B__name__%3D~%22.*drift.*%22%7D

# Test Alertmanager webhook to Airflow
curl -X POST http://alertmanager:9093/api/v1/alerts \
  -H "Content-Type: application/json" \
  -d '[{"labels":{"alertname":"EvidentlyModelDrift","severity":"critical"}}]'

# Check retraining DAG status
docker compose exec airflow-webserver airflow dags list-runs -d retraining_dag
```

### Kubernetes
```bash
# Cluster management
kubectl cluster-info
kubectl get nodes
kubectl get pods -n clinical-mlops
kubectl get svc -n clinical-mlops
kubectl get inferenceservice -n clinical-mlops

# Logs and debugging
kubectl logs <pod-name> -n clinical-mlops -f
kubectl describe pod <pod-name> -n clinical-mlops
kubectl exec -it <pod-name> -n clinical-mlops -- bash

# ArgoCD
kubectl get applications -n argocd
kubectl describe application infrastructure -n argocd
argocd app sync infrastructure
argocd app list

# KServe
kubectl get inferenceservice -n clinical-mlops
kubectl describe inferenceservice adverse-event-predictor -n clinical-mlops
```

---

## Port Reference

| Port | Service | Purpose |
|------|---------|---------|
| 5432 | PostgreSQL (MLflow) | MLflow metadata |
| 5433 | PostgreSQL (Airflow) | Airflow metadata |
| 5434 | PostgreSQL (Kubeflow) | Kubeflow metadata |
| 6379 | Redis | Online features + cache |
| 5540 | Redis Insight | Redis GUI |
| 9000 | MinIO S3 API | Object storage |
| 9001 | MinIO Console | MinIO web UI |
| 9092 | Kafka | Kafka broker |
| 2181 | Zookeeper | Kafka coordination |
| 8090 | Kafka UI | Kafka web UI |
| 8001 | Clinical Gateway | Data ingestion API |
| 8080 | Spark Master UI | Spark monitoring |
| 7077 | Spark Master | Spark cluster |
| 5000 | MLflow | Experiment tracking |
| 8000 | Model Serving (Legacy) | FastAPI prediction endpoint |
| 8085 | Airflow | Orchestration UI |
| 5555 | Flower | Celery monitoring |
| 9090 | Prometheus | Metrics collection |
| 3000 | Grafana | Dashboards |
| 9093 | Alertmanager | Alert routing |
| 9200 | OpenSearch | Log storage |
| 5601 | OpenSearch Dashboards | Log visualization |
| **8086** | **EvidentlyAI Service** | **Model monitoring & drift detection** |

**Kubernetes Services** (via port-forward or Ingress):
- Kubeflow UI: 8080
- KServe InferenceService: Via Istio Gateway (80/443)
- ArgoCD: 8080 (HTTPS)

---

## Security Configuration

**Authentication**:
- JWT (1hr expiration) for API endpoints
- Username/password for admin consoles
- mTLS for service-to-service (Istio)
- API keys for KServe InferenceServices

**Authorization**:
- RBAC (Admin, Data Scientist, Operator, Viewer)
- Kubernetes RBAC for cluster resources
- ArgoCD projects with environment-based RBAC
- Namespace isolation

**Encryption**:
- TLS 1.3 for external communication
- mTLS for internal service mesh (Istio)
- AES-256 for data at rest (production)

**Audit**:
- All access logged (timestamp, user, action, resource, correlation ID)
- Immutable logs in OpenSearch
- Kubernetes audit logging
- Git commit history for GitOps

**Network**:
- Docker network isolation (Compose)
- Kubernetes NetworkPolicies (pod-to-pod)
- Istio AuthorizationPolicies (service-level)
- Firewall rules (cloud provider)

**Compliance**:
- HIPAA Security Rule alignment
- SOC 2 Type II (planned)
- GDPR considerations
- Full data lineage via DVC

**Vulnerability Management**:
- Trivy container scanning (CI/CD)
- Snyk dependency scanning
- Bandit SAST for Python
- Regular security audits

---

## Resources

**Documentation**:
- [Apache Spark](https://spark.apache.org/docs/latest/)
- [Apache Kafka](https://kafka.apache.org/documentation/)
- [Apache Airflow](https://airflow.apache.org/docs/)
- [MLflow](https://mlflow.org/docs/latest/)
- [DVC](https://dvc.org/doc)
- [Kubeflow Pipelines](https://www.kubeflow.org/docs/components/pipelines/)
- [KServe](https://kserve.github.io/website/)
- [Knative Serving](https://knative.dev/docs/serving/)
- [FastAPI](https://fastapi.tiangolo.com/)
- [ArgoCD](https://argo-cd.readthedocs.io/)
- [Istio](https://istio.io/latest/docs/)
- [Argo Rollouts](https://argo-rollouts.readthedocs.io/)
- [Prometheus](https://prometheus.io/docs/)
- [Grafana](https://grafana.com/docs/)
- [EvidentlyAI](https://docs.evidentlyai.com/)

**Guides**:
- Detailed testing: `docs/testing/LEVEL0-4_TEST_GUIDE.md`
- Architecture: `docs/architecture/`
- Runbooks: `docs/runbooks/`
- Migration: `docs/deployment/phase*-*.md`

---

## Success Metrics

| Metric | Target | Current | Validation |
|--------|--------|---------|------------|
| **Data Lineage Coverage** | 100% datasets versioned | 0% | DVC tracking operational |
| **Training Automation** | 100% via Kubeflow | 0% | Legacy training deprecated |
| **Serving Performance** | KServe p95 <500ms | FastAPI: p99 <100ms | Prometheus metrics |
| **Autoscaling** | 1-10 pods based on load | Fixed replicas | HPA validation |
| **Drift Detection** | Hourly checks operational | N/A | EvidentlyAI + statistical tests |
| **EvidentlyAI Coverage** | 100% models monitored | 0% | EvidentlyAI dashboards |
| **Retraining Automation** | Alert → deploy <4h | Manual | E2E test with EvidentlyAI |
| **Rollback Speed** | <5 minutes | N/A | Emergency drill |
| **Zero Downtime** | No interruptions | ✅ Operational | Uptime monitoring |
| **Cache Hit Rate** | >70% | 70% ✅ | Redis metrics |

---

**For issues**: Check logs (`./pipeline-manager.sh -l --level <N>`), consult troubleshooting section, review runbooks (`docs/runbooks/`), or create issue in project repository.

**Enterprise Support**: For migration assistance, contact the MLOps platform team or consult the deployment guides in `docs/deployment/`.