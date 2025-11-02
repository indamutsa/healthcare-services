# Phase 1 – DVC Setup

Goal: Establish immutable data lineage for bronze, silver, gold, and feature datasets.

## Tasks
- Initialize DVC in the repository: `dvc init`
- Configure MinIO remote (`s3://clinical-mlops/dvc`) with credentials from `.env`.
- Automate DVC `add` and `push` steps within ingestion and processing workflows.
- Record dataset metadata (source, timestamp, job ID) in commit messages.

## Validation Checklist
- Bronze ingestion jobs create `.dvc` files and push data to MinIO.
- Silver/gold transformation jobs capture DVC hashes after each run.
- Feature generation tasks tag offline partitions with DVC metadata.
- Restore test: `dvc checkout` reproduces historical dataset snapshots.

## Deliverables
- Updated runbooks covering DVC operations (`docs/runbooks/dvc-data-versioning.md`).
- Automation scripts integrated with Airflow/Kubeflow.
- DVC remote access policies reviewed with security team.

Mark this phase complete when all Level 0-3 datasets have automated lineage coverage.
