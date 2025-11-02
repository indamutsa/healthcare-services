# Model Lifecycle Blueprint

This document traces models from hypothesis through deployment following the Level 4-6 flow described in `.codex/AGENTS.md`.

## Lifecycle Stages
1. **Experiment Design**
   - Data scientists branch from `main`, pull latest gold datasets, and log experiment intent in MLflow.
   - Notebooks reference DVC-tracked datasets to guarantee reproducibility.
2. **Training & Validation**
   - Kubeflow Pipelines orchestrate training jobs with dedicated components for data prep, feature retrieval, training, and evaluation.
   - Metrics, parameters, and artifacts register in MLflow; evaluation results gate promotion.
3. **Packaging**
   - Successful runs create model packages stored in MinIO and referenced by DVC for audit history.
   - KServe inference services are templated via GitOps manifests; FastAPI fallback images build concurrently.
4. **Deployment**
   - Argo Rollouts executes canary releases watching Prometheus + EvidentlyAI metrics.
   - Rollback plans are defined per model family and validated during staging.
5. **Monitoring & Feedback**
   - EvidentlyAI compares live predictions with baselines; drift alerts fan out through Alertmanager.
   - Redis stores prediction metadata and response times for compliance review.
6. **Retraining Loop**
   - Airflow/Kubeflow DAGs retrigger pipelines when drift or manual triggers occur.
   - Updated packages follow the same promotion workflow with DVC + MLflow lineage markers.

## Governance Controls
- Every stage records a DVC commit reference and Git hash.
- Promotion requires sign-off captured in GitOps PRs.
- Security scans (Trivy, SonarQube) run on training and serving images before deployment.

## Incident Response
- Consult `docs/runbooks/kserve-model-deployment.md` and `docs/runbooks/kubeflow-rollback.md` when production issues arise.
- Use `docs/troubleshooting/performance-tuning.md` to diagnose latency or throughput concerns.

Keep this lifecycle up to date when new automated checks or validation gates are introduced.
