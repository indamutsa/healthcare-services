# MLflow tracking and model registry

**Status** Accepted  
**Date** 2026-12-15 (recorded retroactively)

## Context

Training needs run history and serving needs a stable identifier for model artifacts.

## Decision

Keep MLflow tracking metadata in PostgreSQL and artifacts in MinIO. Training logs candidate metrics and attempts to register the selected model as `adverse-event-predictor`. Serving resolves a model through MLflow.

## Consequences

Training and inference can run separately. Deploying a new model requires a compatible feature contract and a version or stage the serving service can resolve.

## Evidence

[MLflow deployment](../../../docker-compose.yml), [training pipeline](../../../applications/ml-training/training/pipeline.py), [serving application](../../../applications/model-serving/).
