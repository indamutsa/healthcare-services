# Clinical Trials MLOps Architecture

This document maps the eight-level platform architecture in `.codex/AGENTS.md` to the services available in this repository. Use it as the canonical reference for design reviews and onboarding.

## Architectural Principles
- **Layered progression** – Each level depends only on lower tiers. Teams can iterate safely within a level.
- **Immutable lineage** – DVC captures every dataset, feature extract, and model artefact.
- **Dual-store features** – Offline history in MinIO, online low-latency features in Redis.
- **GitOps everywhere** – ArgoCD manages declarative manifests; Argo Rollouts enforces progressive delivery.
- **Security first** – JWT, mTLS, RBAC, encryption, and audit logging are mandatory controls.

## Level Overview
| Level | Focus | Responsibilities | Key Components |
| ----- | ----- | ---------------- | -------------- |
| 0 | Infrastructure | Core storage, messaging, caching, lineage backend | MinIO, PostgreSQL, Redis, Kafka, DVC remote |
| 1 | Data Ingestion | Capture clinical payloads, bridge external queues | Clinical Gateway, Lab Processor, IBM MQ bridge, Kafka topics |
| 2 | Data Processing | Transform bronze→silver→gold, validate quality | Spark streaming/batch jobs, Great Expectations, DVC pipelines |
| 3 | Feature Engineering | Generate temporal/clinical/contextual features | Feature service, MinIO parquet partitions, Redis online sync |
| 4 | ML Pipeline | Train, track, and stage models | Kubeflow Pipelines, MLflow, KServe, FastAPI fallback |
| 5 | Orchestration | Automate retraining & promotion | Airflow, scheduler hand-offs, approval workflows |
| 6 | Observability | Monitor data, models, infrastructure | Prometheus, Grafana, EvidentlyAI, OpenSearch adapters |
| 7 | Platform | Service mesh, rollout automation, GitOps | Istio, ArgoCD, Argo Rollouts, Knative |
| 8 | Security | Continuous assurance | Trivy, SonarQube, OWASP ZAP, Burp Suite, Metasploit |

## Data Path
1. **External systems** submit payloads through Kafka or the REST APIs.
2. Ingestion services persist immutable bronze data to MinIO and version it with DVC.
3. Spark jobs transform data to silver/gold tiers and annotate commits with metadata.
4. Feature pipelines compute derived signals, backfill offline partitions, and push hot keys to Redis.
5. Kubeflow pipelines train models with MLflow tracking; validated models ship via KServe or FastAPI fallback.
6. Observability stack ingests metrics, traces, and drift signals; orchestration layers trigger retraining when necessary.

## Network & Security Considerations
- Internal services communicate through Istio with mutual TLS once Level 7 is enabled.
- External access points expose authenticated endpoints only; console access requires VPN or port-forward.
- Secrets are injected via GitOps or runtime secret stores; never commit credentials to this repo.

## Future Enhancements
- Expand Kubernetes-native operations to cover Level 8 security automation.
- Adopt feature store metadata cataloguing for compliance reporting.
- Integrate automated rollback evidence into audit dashboards.

Keep this document updated whenever architecture diagrams evolve or new services join a level.
