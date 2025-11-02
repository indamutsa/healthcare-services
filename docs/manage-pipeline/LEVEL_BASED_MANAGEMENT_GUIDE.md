# Level-Based Management Guide

This guide explains how to operate multiple platform levels simultaneously while keeping dependencies intact.

## Dependency Rules
- Levels are additive; Level `N` includes all levels `< N`.
- Services are grouped in Docker Compose profiles that mirror level boundaries.
- Stopping a lower level requires stopping higher levels first to avoid orphaned services.

## Typical Scenarios
### Data Engineering Sprint
```bash
./pipeline-manager.sh --start --level 3
./pipeline-manager.sh --logs --level 2
./pipeline-manager.sh --compare-stores --level 3
```

### ML Experimentation
```bash
./pipeline-manager.sh --start --level 4
./pipeline-manager.sh --health-check --level 4
export MLFLOW_TRACKING_URI=http://localhost:5000
```

### Observability Validation
```bash
./pipeline-manager.sh --start --level 6
./pipeline-manager.sh --summary --level 6
```

## Maintenance Windows
- Announce downtime before `--clean --level all` operations.
- Snapshot MinIO and PostgreSQL volumes when performing upgrades.
- Follow runbooks for rollback procedures if health checks fail.

Keep this guide updated when level compositions or CLI behaviors change.
