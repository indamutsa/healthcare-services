# Phase 3 – KServe Deployment

Goal: Transition production serving from FastAPI-only deployments to KServe with Istio-managed traffic control.

## Tasks
- Define KServe InferenceService manifests per model family (GitOps managed).
- Configure storage URIs pointing to MLflow artifacts in MinIO.
- Set up canary traffic splitting using Argo Rollouts + Istio VirtualServices.
- Maintain FastAPI fallback deployment for redundancy until KServe is validated.

## Validation Checklist
- Canary rollout deploys new model version and promotes after successful metrics.
- Prometheus scrapes KServe metrics (request rate, latency, error codes).
- EvidentlyAI integrates with KServe response logs for drift detection.
- Rollback path tested to previous version in <5 minutes.

## Deliverables
- Updated deployment runbooks (`docs/runbooks/kserve-model-deployment.md`).
- Automated tests hitting `/v1/predict` for regression coverage.
- Documentation for SRE handoff including alert thresholds.

Complete this phase once KServe is the default serving layer and FastAPI is demoted to contingency use.
