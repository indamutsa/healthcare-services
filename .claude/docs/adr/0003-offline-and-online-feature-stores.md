# Offline and online feature stores

**Status** Accepted  
**Date** 2026-12-15 (recorded retroactively)

## Context

Training needs historical feature partitions. Online consumers need current features by patient.

## Decision

Write dated Parquet features to MinIO and current patient features to Redis. Calculate the future-event target for offline training rows.

## Consequences

The offline store supports repeatable training and Redis supports current lookups. Changes to feature definitions need checks in both outputs. The inference API accepts feature values from the request and its Redis prediction cache serves a separate purpose.

## Evidence

[Feature store](../../../applications/feature-engineering/feature_store.py), [feature pipeline](../../../applications/feature-engineering/pipeline.py), [serving API](../../../applications/model-serving/api.py).
