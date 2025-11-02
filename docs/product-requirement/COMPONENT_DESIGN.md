# Component Design Overview

This document links product capabilities to the platform components delivering them.

## Data Lifecycle Components
- **Clinical Gateway & Lab Processor** – Collect trial events, enforce schema validation, route to Kafka and MinIO.
- **Spark Processing Jobs** – Transform bronze→silver→gold, execute quality gates, and log lineage metadata.
- **Feature Service** – Generates derived features, synchronizes offline/online stores, handles feature freshness validation.

## ML Lifecycle Components
- **Kubeflow Pipelines** – Execute modular training workflows with MLflow integration.
- **MLflow** – Central registry for metrics, parameters, artifacts, and model versions.
- **KServe + FastAPI** – Serve models with canary support and fallback path.

## Operations & Governance
- **Airflow** – Manages scheduled processing and retraining workflows.
- **Prometheus/Grafana/EvidentlyAI** – Provide observability and drift monitoring aligned to SLOs.
- **ArgoCD/Argo Rollouts** – Handle GitOps sync, progressive delivery, and rollback automation.
- **Security Tooling** – Trivy, SonarQube, OWASP ZAP, Burp Suite deliver ongoing assessment.

Each component must expose metrics, logs, and alerts that tie back to user-facing requirements.
