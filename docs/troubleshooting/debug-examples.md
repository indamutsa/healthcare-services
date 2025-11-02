# Troubleshooting: Debug Examples

Use these scenarios to practice debugging workflows or to reference during live incidents.

## Example 1 – Stuck Spark Job
1. Observe `pipeline-manager.sh --logs --level 2` showing job stuck at start.
2. Check Spark UI; identify executor pending due to insufficient memory.
3. Update `spark-submit` configuration via GitOps to increase executor memory.
4. Redeploy, rerun job, and confirm silver partitions update.

## Example 2 – Drift Alert Without Cause
1. EvidentlyAI raises drift alert; Grafana metrics normal.
2. Investigate feature parity: `./pipeline-manager.sh --compare-stores --level 3`.
3. Discover Redis sync lagged due to Airflow DAG failure.
4. Restart DAG, rerun sync, close incident after alert clears.

## Example 3 – KServe Prediction Errors
1. `/v1/predict` requests return 503 errors.
2. Check KServe pods; logs show MinIO authentication failure.
3. Rotate MinIO credentials and update secret via GitOps.
4. Resync ArgoCD, confirm predictions succeed, monitor metrics.

## Example 4 – Missing DVC Snapshot
1. Data science team cannot retrieve historical dataset.
2. Run `dvc status`; find pending pushes due to earlier failure.
3. Re-run `dvc push`, commit metadata, and notify team.
4. Update automation to alert on failed pushes.

## Example 5 – Argo Rollouts Stalled
1. Deployment stuck at 50% canary with high error rate.
2. Inspect analysis template results; failing due to latency regression.
3. Abort rollout, investigate model performance, retrain with updated features.
4. Relaunch rollout after validation passes.

Add new scenarios as the platform evolves to keep institutional knowledge current.
