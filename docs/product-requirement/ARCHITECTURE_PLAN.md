# Architecture Plan

This plan anchors the architecture decisions necessary to deliver the platform vision in `.codex/AGENTS.md`.

## Goals
- Provide a modular eight-level stack that supports regulated clinical workloads.
- Maintain end-to-end lineage for data and models.
- Enable continuous delivery with automated testing, observability, and rollback.

## Key Decisions
1. **Layered Levels** – Levels 0-8 define clear ownership boundaries; services are only allowed to depend on lower levels.
2. **Data Lake on MinIO + DVC** – Ensures immutable history for bronze, silver, gold, and feature datasets.
3. **Dual Feature Store** – Redis for low-latency serving, MinIO for offline analytics.
4. **Kubeflow + MLflow + KServe** – Standardizes training, tracking, and serving workflows.
5. **GitOps Governance** – ArgoCD and Argo Rollouts enforce declarative infrastructure and safe promotions.
6. **Observability First** – Prometheus, Grafana, EvidentlyAI, and OpenSearch deliver metrics, drift, and logs.
7. **Security Automation** – Progressive rollout of scanning, pen-testing, and mTLS to meet compliance.

## Roadmap Alignment
- Phase 1 focuses on DVC lineage and ingestion hardening.
- Phases 2-3 migrate training/serving to Kubeflow + KServe.
- Phases 4-5 expand observability and automation loops.
- Future Phase 6 addresses continuous security monitoring.

## Risks & Mitigations
- **Data Consistency**: Use Great Expectations and DVC checks before promoting datasets.
- **Deployment Drift**: Rely on GitOps sync and automated health checks.
- **Compliance Gaps**: Maintain audit logs and regular security reviews; align with Level 8 roadmap.

Update this plan when architectural decisions shift or new capabilities are added.
