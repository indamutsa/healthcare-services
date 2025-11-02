# Runbook: Model Retraining

**Audience**: ML Engineers, Data Scientists  
**Use Case**: Manual retraining when automation is disabled or additional validation is required.

## Preconditions
- Confirm drift alert or business requirement necessitates retraining.
- Ensure Levels 0-4 are running and datasets are up to date.
- Collect latest DVC hashes for bronze/silver/gold and feature datasets.

## Steps
1. **Kick Off Training**
   ```bash
   kubectl port-forward svc/ml-pipelines-ui -n kubeflow 8080:80
   ```
   - Launch retraining pipeline with parameters:
     - `dataset_version`
     - `feature_snapshot`
     - `experiment_name`
2. **Monitor Run**
   - Watch Kubeflow UI or component logs.
   - Capture MLflow run ID for reference.
3. **Evaluate Results**
   - Validate metrics (accuracy, AUC, calibration) against acceptance criteria.
   - Review validation dataset performance and fairness checks if applicable.
4. **Register Model**
   - Promote MLflow run to `Staging` or `Production` per governance rules.
   - Ensure artifact stored in MinIO with correct tags.
5. **Prepare Deployment**
   - Update KServe manifest in Git branch with new `storageUri`.
   - Follow deployment runbook for rollout.

## Documentation
- Record retraining cause, dataset hashes, MLflow run ID, and validation metrics in change log.
- Update EvidentlyAI baseline configuration if distribution shifts.

## Troubleshooting
- Pipeline failures: inspect component logs and resource limits.
- Missing artifacts: verify MinIO connectivity and DVC push operations.
- Metric regressions: analyze feature drift or data quality issues before promoting.

Escalate to platform team if pipeline infrastructure issues persist beyond two retries.
