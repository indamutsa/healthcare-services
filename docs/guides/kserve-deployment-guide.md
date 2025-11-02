# KServe Deployment Guide

This hands-on guide walks through deploying an updated model via KServe with GitOps controls.

## Prerequisites
- Level 4+ services running on Kubernetes.
- Model artifact registered in MLflow with signature and input schema.
- Git access to the `serving` manifests repository.

## Steps
1. **Prepare InferenceService Manifest**
   ```yaml
   apiVersion: serving.kserve.io/v1beta1
   kind: InferenceService
   metadata:
     name: clinical-risk-model
     namespace: serving
   spec:
     predictor:
       model:
         modelFormat:
           name: sklearn
         storageUri: s3://clinical-mlops/mlflow/1234/artifacts/model
         runtime: kserve-mlflow-runtime
   ```
2. **Create GitOps PR**
   - Update manifest storage URI with new MLflow run ID.
   - Add release notes and validation metrics to PR description.
3. **Monitor Rollout**
   ```bash
   watch kubectl get ksvc,po -n serving
   watch kubectl get rollout -n serving clinical-risk-model
   ```
4. **Validate**
   ```bash
   curl -X POST \
     http://localhost:8000/v1/predict \
     -H 'Content-Type: application/json' \
     -d '{"patient_id": "P-12345", "features": [0.4, 0.1, 0.7]}'
   ```
   - Cross-check metrics in Prometheus/Grafana.
   - Ensure EvidentlyAI dashboards show new baseline snapshots.

5. **Finalize**
   - Merge PR after Argo Rollouts finishes canary phase.
   - Update runbooks and change log with deployment details.

Use this guide during on-call rotations or model release rehearsals.
