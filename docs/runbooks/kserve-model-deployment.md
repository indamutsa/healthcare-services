# Runbook: KServe Model Deployment

**Audience**: ML Engineers, SRE  
**Scope**: Deploying or updating inference services managed by KServe and Argo Rollouts.

## Preparation
- Confirm new model is registered in MLflow with validation metrics.
- Ensure GitOps repository has branch with updated InferenceService manifest.
- Notify on-call about planned deployment window.

## Deployment Steps
1. **Update Manifest**
   - Modify `storageUri` and annotations in Git branch.
   - Submit PR referencing MLflow run ID and validation evidence.
2. **Merge & Sync**
   - After approval, merge PR to target branch.
   - ArgoCD syncs manifest automatically; monitor rollout via:
     ```bash
     watch kubectl get rollout,inferenceservice -n serving
     ```
3. **Canary Verification**
   - Observe metrics in Grafana (latency, error rate).
   - Check EvidentlyAI for early drift indications.
   - Run regression smoke tests against `/v1/predict`.
4. **Promotion**
   - When success criteria met, allow rollout to progress to 100%.
   - If manual promotion required:
     ```bash
     kubectl argo rollouts promote <rollout-name> -n serving
     ```

## Rollback Procedure
- Execute `kubectl argo rollouts abort <rollout-name> -n serving`.
- Validate FastAPI fallback service if KServe remains unhealthy.
- Document incident and consider reverting GitOps commit if necessary.

## Post-Deployment
- Update change log with deployment details.
- Capture final metrics snapshot (latency, accuracy) for audit.
- Reset EvidentlyAI baseline if model behavior changed significantly.

Keep this runbook aligned with deployment automation updates and security requirements.
