# Clinical Trials MLOps Platform

Enterprise-grade, HIPAA-aligned MLOps environment for the full clinical trial data lifecycle. The platform enforces layered responsibilities so every team can evolve its tier without breaking lower levels, while preserving data lineage, automated retraining, and progressive delivery guarantees described in `.codex/AGENTS.md`.

## Why Teams Rely on This Stack
- Eight progressive levels guarded by the `pipeline-manager.sh` CLI; higher tiers never start without their prerequisites.
- Bronze → Silver → Gold data lake managed by DVC so every dataset, feature bundle, and model has immutable lineage.
- Dual-store feature pattern (MinIO offline, Redis online) keeps experimentation and serving in sync.
- GitOps-native operations: declarative manifests, ArgoCD automation, Argo Rollouts for canaries/blue-green.
- Secure-by-default foundation with JWT, mTLS, RBAC, and audit logging aligned to regulated clinical workflows.
- Continuous learning loop under active development: drift detection DAGs emit alerts, but Kubeflow and KServe promotion still require fully wired cluster services.

## Level-Based Architecture
| Level | Capability | Key Services | Compose Profile | Status |
| ----- | ---------- | ------------ | ---------------- | ------ |
| 0 | Infrastructure | MinIO, PostgreSQL (MLflow/Airflow/Kubeflow), Redis, Kafka, Zookeeper, Kafka UI, Redis Insight | *(base)* | ✅ Production |
| 1 | Data Ingestion | IBM MQ bridge, Clinical Gateway API, Lab Results Processor, Kafka producers/consumers | `data-ingestion` | ✅ Production |
| 2 | Data Processing | Spark master/workers, streaming + batch ETL, Great Expectations validation, DVC lineage sync | `data-processing` | ✅ Production |
| 3 | Feature Engineering | Feature service, offline parquet store, Redis online store, sync utilities, feature validation | `features` | ✅ Production |
| 4 | ML Pipeline | MLflow, Kubeflow training pipelines, KServe/FastAPI serving bridge, lineage capture | `ml-pipeline` | 🔄 Migration |
| 5 | Orchestration | Airflow + Kubeflow DAGs, automated retraining triggers, promotion gates | `orchestration` | 🔄 Enhancement |
| 6 | Observability | Prometheus, Grafana, EvidentlyAI drift service, OpenSearch logging adapters | `observability` | 🔄 Enhancement |
| 7 | Platform | ArgoCD, Istio service mesh, Argo Rollouts, Knative/KServe controllers | `platform` | ✅ Production (95%) |
| 8 | Security | Trivy, SonarQube, OWASP ZAP, Burp Suite, pen-test harness | `security` | 📋 Planned |

> Bring up any level with `pipeline-manager.sh --start --level <N>`. The CLI adds dependent levels automatically and never opens browser windows—check endpoints manually when you need them.

> ⚠️ Levels 4-6 still rely on external infrastructure (Kubeflow API, MLflow registry backend, Alertmanager). In the local compose stack several tasks fall back to mock behavior or stop at artifact generation; wire the real services before expecting automated promotion or alerts.

## Core Data & ML Lifecycle
1. **Ingest & Stage** – Clinical payloads arrive via REST/MQ, land in Kafka, and land as immutable Bronze parquet in MinIO with DVC lineage tags.
2. **Process & Validate** – Spark streaming/batch jobs cleanse, normalize, and publish Silver datasets while Great Expectations enforces schemas.
3. **Feature Engineering** – 120+ temporal/clinical/contextual features generated offline, then synchronized to Redis for low-latency serving.
4. **Train & Register** – Kubeflow pipelines execute training, MLflow tracks artifacts/metrics, and DVC captures model + data provenance.
5. **Serve & Monitor** – KServe/Knative hosts live models, FastAPI bridge stays available as a fallback, and EvidentlyAI monitors drift.
6. **Orchestrate & Deliver** – Airflow/Kubeflow DAGs coordinate retraining, ArgoCD + Argo Rollouts deliver updates with automated rollback.

> The compose baseline produces trained artifacts (model, metrics, manifests) but stops short of applying them to KServe or Argo unless Kubeflow, Kubernetes, and Alertmanager endpoints are reachable. Treat the generated manifests as hand-off assets when running locally.

## Operating the Platform

### Prerequisites
- Docker 24+ with Docker Compose v2
- Python 3.11+ for helper scripts
- `jq` and `curl` for quick diagnostics

### Bootstrap Helpers
```bash
chmod +x pipeline-manager.sh enhance-terminal.sh alpine-setup.sh
./enhance-terminal.sh   # optional terminal customizations
./alpine-setup.sh       # optional package setup for lightweight environments
```

### Typical Workflows
```bash
# Start core infrastructure
./pipeline-manager.sh --start --level 0

# Launch ingestion + processing and check their health
./pipeline-manager.sh --start --level 2 --summary --health-check

# Roll the full ML workflow stack (levels 0-4)
./pipeline-manager.sh --start --level 4

# Restart observability after config updates
./pipeline-manager.sh --restart-rebuild --level 6

# Clean all containers, networks, and volumes when resetting the stack
./pipeline-manager.sh --clean --level all
```

### Command Reference
`pipeline-manager.sh` wraps Docker Compose profiles and exposes consistent verbs:
- `--start|--stop|--restart-rebuild|--clean` manage lifecycle.
- `--level <0-8|all>` selects the target tier.
- `-s/--summary`, `-h/--health-check`, `-l/--logs`, `-v/--visualize`, `-d/--demo-data` compose extra diagnostics.
- Feature store helpers (Levels ≥3): `--compare-stores`, `--inspect-feature-volume`, `--query-offline-features`, `--query-online-features`.

## Observability & Validation
- Run `./pipeline-manager.sh -s -h --level 4` after data or model changes for a quick smoke test.
- Follow `docs/testing/LEVEL0-4_TEST_GUIDE.md` for end-to-end validation of ingestion, processing, features, and serving.
- Leverage EvidentlyAI dashboards and Prometheus alerts for drift or performance regressions; Airflow/Kubeflow DAGs automate downstream retraining once drift is confirmed.
- Capture DVC checkpoints before major data updates and after retraining to maintain audit-ready lineage.

## Service Endpoints (manual access)
| Service | URL | Level | Notes |
| ------- | --- | ----- | ----- |
| MinIO Console | http://localhost:9001 | 0 | `minioadmin` / `minioadmin` |
| Kafka UI | http://localhost:8090 | 0 | Inspect topics and consumers |
| Redis Insight | http://localhost:5540 | 0 | Review online feature keys |
| Spark Master UI | http://localhost:8080 | 2 | Streaming/batch monitoring |
| MLflow Tracking | http://localhost:5000 | 4 | Experiments & model registry |
| Model Serving API | http://localhost:8000 | 4 | `/health`, `/ready`, `/v1/predict` |
| Kubeflow Pipelines | http://localhost:8080 (port-forward) | 4 | `kubectl port-forward svc/ml-pipelines-ui 8080:80` |
| Airflow Webserver | http://localhost:8085 | 5 | DAG monitoring |
| Prometheus | http://localhost:9090 | 6 | Metrics queries |
| Grafana | http://localhost:3000 | 6 | Dashboards & alerts |
| EvidentlyAI | http://localhost:8086 | 6 | Drift detection UI |
| ArgoCD | https://localhost:8080 | 7 | GitOps control plane |

## Repo Map
```
clinical-trials-service/
├── applications/            # Ingestion, processing, feature, training, serving services
├── docs/                    # Architecture, runbooks, deployment guides
├── orchestration/           # Airflow DAGs, Kubeflow pipelines, automation assets
├── monitoring/              # Prometheus rules, Grafana dashboards, Evidently configs
├── operations/              # Demo generators, automation scripts, data utilities
├── pipeline-manager.sh      # Level orchestration CLI
├── docker-compose.yml       # Service and profile definitions
└── tests/                   # Validation suites
```

## Roadmap & Focus Areas
- Complete Kubeflow ↔︎ KServe migration with automated validation gates.
- Expand orchestration DAGs so EvidentlyAI drift events trigger retraining and promotion checklists.
- Harden observability with shared SLO dashboards, alert routing, and OpenSearch audit trails.
- Finalize Istio mTLS posture and GitOps progressive delivery coverage.
- Stand up continuous security scanning and penetration rehearsal workflows.

## Contributing
1. Branch from `main` and scope changes to the levels they affect.
2. Start required tiers locally (`./pipeline-manager.sh --start --level 4`) and validate using the testing guide.
3. Update documentation (README, runbooks, diagrams) and capture DVC lineage if data artifacts change.
4. Submit a PR with verification notes, logs/dashboards where useful, and retraining outcomes when applicable.

We design for regulated clinical workflows—protect PHI, maintain lineage, and keep automation auditable in every change.

