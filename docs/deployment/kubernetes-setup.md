# Kubernetes Setup Checklist

Use this checklist before deploying the platform beyond Docker Compose.

## Cluster Requirements
- Kubernetes v1.27+ with autoscaling enabled.
- Nodes sized for GPU workloads if training requires it.
- Storage classes for block (PostgreSQL) and object gateways (MinIO).

## Core Add-ons
- Istio service mesh with mutual TLS enforced.
- ArgoCD for GitOps synchronization.
- Prometheus Operator and Grafana for observability.
- Cert-Manager for TLS certificate automation.

## Namespace Layout
| Namespace | Purpose |
|-----------|---------|
| `data-plane` | MinIO, Kafka, Redis, ingestion services |
| `processing` | Spark jobs, feature pipelines |
| `ml` | Kubeflow training components, MLflow |
| `serving` | KServe, FastAPI fallback |
| `observability` | Prometheus, Grafana, EvidentlyAI, Alertmanager |
| `platform` | ArgoCD, Istio control plane |

## GitOps Integration
- Each namespace managed by an ArgoCD Application.
- Use app-of-apps pattern to group related services per level.
- Lock production sync windows behind change approvals.

## Security Baseline
- Enable network policies restricting namespace communication paths.
- Configure secrets via sealed-secrets or external secret stores.
- Scan container images with Trivy before promotion.

Update this checklist when cluster tooling or namespace responsibilities change.
