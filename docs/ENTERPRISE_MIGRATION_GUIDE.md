# Enterprise Migration Guide

**Objective**: Deliver the Level 0-7 platform described in `.codex/AGENTS.md` while keeping clinical trial operations online. Each phase hardens a level and introduces automation and observability required for regulated workloads.

## Phase 0 – Foundation Alignment
- Validate infrastructure provisioning scripts for MinIO, PostgreSQL, Redis, Kafka, and DVC remote storage.
- Confirm GitOps repository structure and bootstrap ArgoCD with read-only access.
- Document environment-specific secrets in your platform vault (never in Git).

## Phase 1 – Data Ingestion & Processing
- Bridge IBM MQ into Kafka topics and deploy the Clinical Gateway plus Lab Processor.
- Enable DVC versioning on Bronze datasets with automated commits per batch.
- Stand up Spark streaming/batch jobs and Great Expectations suites for schema enforcement.

## Phase 2 – Feature Engineering & ML Foundations
- Promote feature service, offline parquet partitions, and Redis sync utilities.
- Configure MLflow backend on PostgreSQL and register initial experiment templates.
- Integrate EvidentlyAI baseline captures so drift detection can compare production signals.

## Phase 3 – Kubeflow & KServe Migration
- Port existing Airflow training to Kubeflow Pipelines; use MLflow tracking nodes for lineage.
- Deploy KServe inference services behind Istio with blue/green staged rollouts.
- Maintain FastAPI serving bridge for fallbacks until KServe is fully validated.

## Phase 4 – Orchestration & Automation Loop
- Compose Airflow ↔ Kubeflow hand-offs so retraining DAGs trigger Kubeflow pipelines.
- Implement EvidentlyAI alert → retrain → promotion workflow with manual approval gates.
- Capture DVC lineage snapshots before and after every automated deployment.

## Phase 5 – Observability Hardening
- Standardize Prometheus metrics packages per service and publish Grafana SLO dashboards.
- Expand OpenSearch ingest for audit logs, tie to compliance reporting.
- Wire Alertmanager to on-call rotations with runbook references.

## Phase 6 – Platform & Security Wrap-Up
- Enforce Istio mTLS for east-west traffic and Argo Rollouts for canaries.
- Introduce continuous security scanning (Trivy, SonarQube, OWASP ZAP) in CI/CD.
- Run penetration rehearsal using Burp Suite and Metasploit harnesses, documenting findings.

## Exit Criteria Checklist
- ✅ All Levels 0-7 running through GitOps with automated health checks.
- ✅ Drift detection triggers retraining DAGs and raises notifications.
- ✅ Rollbacks complete in <5 minutes via Argo Rollouts.
- ✅ Security posture documented with current evidence for HIPAA audits.

Use this guide as the north star for stakeholder updates. Link sprint artifacts back to the relevant phase and update this file once milestones shift.
