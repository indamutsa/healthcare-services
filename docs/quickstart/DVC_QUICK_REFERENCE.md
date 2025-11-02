# DVC Quick Reference

This cheat sheet covers the DVC commands used across Levels 0-4. It assumes the platform has been bootstrapped as described in `README.md`.

## Environment Setup
```bash
export DVC_REMOTE=storage
export MLFLOW_S3_ENDPOINT_URL=http://localhost:9000
export AWS_ACCESS_KEY_ID=minioadmin
export AWS_SECRET_ACCESS_KEY=minioadmin
```

Initialize DVC (one-time per clone):
```bash
dvc init
dvc remote add -d ${DVC_REMOTE} s3://clinical-mlops/dvc
dvc remote modify ${DVC_REMOTE} endpointurl http://minio:9000
```

## Daily Commands
| Task | Command | Notes |
|------|---------|-------|
| Track new dataset | `dvc add data/bronze/<dataset>/date=<YYYY-MM-DD>/` | Run from repo root |
| Push artifacts | `dvc push` | Uses configured remote |
| Check status | `dvc status` | Ensures no pending pushes |
| Restore snapshot | `dvc checkout <path>` | Works with Git commit checkout |
| List remotes | `dvc remote list` | Verifies configuration |

## Automation Hooks
- Airflow and Spark jobs call `dvc add`/`dvc push` after successful runs.
- Kubeflow pipelines log dataset hashes to MLflow for lineage.
- Git commits must include DVC-generated `.dvc` files.

## Troubleshooting
- If `dvc push` fails, check MinIO credentials and network reachability.
- Use `dvc status -c` to compare working tree against cloud remote.
- Reference runbooks in `docs/runbooks/dvc-data-versioning.md` for incident resolution.

Keep this reference updated when dataset locations or remote settings change.
