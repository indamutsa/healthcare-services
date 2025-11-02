# Runbook: Automated Deployment Incident Response

**Audience**: SRE, Platform Engineers  
**Scenario**: Automated GitOps/KServe deployment introduces instability or fails mid-rollout.

## Detection
- Alert from Argo Rollouts (analysis failure or paused canary).
- Elevated error rates or latency observed in Prometheus/Grafana.
- Manual smoke tests failing post-deployment.

## Immediate Actions
1. Halt rollout:
   ```bash
   kubectl argo rollouts abort <rollout-name> -n serving
   ```
2. Route traffic back to previous revision (Argo Rollouts handles automatically).
3. Validate FastAPI fallback if available.

## Investigation
- Review recent GitOps commit containing deployment changes.
- Inspect KServe, application, and Istio logs in OpenSearch.
- Check MLflow run data to confirm correct model was deployed.

## Remediation Options
- Fix configuration or image issue, push new commit, and resync via ArgoCD.
- Roll back GitOps commit if immediate resolution unavailable.
- If problem stems from upstream data/model, coordinate with ML team for new artifact.

## Communication
- Update incident channel with status, blast radius, and mitigation progress.
- Notify stakeholders when rollback complete and metrics stabilize.

## Post-Incident Review
- Document root cause, contributing factors, and corrective actions.
- Add automated tests or rollout analysis templates to prevent recurrence.
- Update this runbook and related deployment guides if process changes.
