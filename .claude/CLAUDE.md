# Clinical Trials MLOps Platform

This repository is a local MLOps stack for synthetic clinical trial data. It turns patient events into features, trains a binary classifier for `adverse_event_24h`, and serves predictions from the MLflow model `adverse-event-predictor`. The Level 9 trial assistant answers questions over PostgreSQL trial tables and indexed protocol and visit text. Levels 0–6 and 9 run in Docker Compose. Level 7 is a set of Kustomize manifests that has not been run on a cluster in this repository, and Level 8 is planned.

## Golden rules

- Use synthetic clinical records and identifiers throughout the stack.
- Keep secrets out of the repository, logs and examples. Reference environment variables by name.
- Use the dedicated PostgreSQL reader and the SQL guard on every trial assistant query.
- Keep level dependencies downward. Level 9 starts with Level 0 and can consume Level 2 Silver data. Level 7 uses its own deployment path.
- Update the docs and configuration template when behavior or configuration changes. Record cross-level design decisions in an ADR.

## Common commands

Run these from the repository root. Set `N` to a supported Compose level (0–6 or 9).

| Task | Command |
| --- | --- |
| Start a level | `./pipeline-manager.sh --start --level N` |
| Check health | `./pipeline-manager.sh --health-check --level N` |
| Follow logs | `./pipeline-manager.sh --logs --level N` |
| Show status | `./pipeline-manager.sh --summary --level N` |
| Rebuild a level | `./pipeline-manager.sh --restart-rebuild --level N` |
| Check Compose services | `docker compose ps -a` |
| Stop a level (keeps data) | `./pipeline-manager.sh --stop --level N` |
| Delete containers and volumes after confirmation | `./pipeline-manager.sh --reset` |
| Train a model (set `TRAIN_START_DATE` and `TRAIN_END_DATE` in `.env` first) | `./pipeline-manager.sh --run-training --level 4` |
| Ingest the assistant corpus | `./pipeline-manager.sh --rag-ingest --level 9` |
| Run lint, unit tests and shell syntax checks | `.claude/scripts/dev-check.sh` |
| Run Python unit tests | `pytest tests/unit -v` |

Read the [runbook](docs/runbooks.md) for volume behavior, Level 6 probes and Level 7 deployment. The Level 9 MCP server uses `http://localhost:8011/mcp` and the `MCP_AUTH_TOKEN` environment variable.

## Where things live

| Path | Contents |
| --- | --- |
| [Compose](../docker-compose.yml), [manager](../pipeline-manager.sh) and [level scripts](../scripts/) | Local runtime and lifecycle for Levels 0–6 and 9. |
| [Applications](../applications/) | Ingestion, Spark, features, training, serving, monitoring and clinical RAG. |
| [Orchestration](../orchestration/) | Airflow DAGs, plugins and tests, plus Kubeflow pipeline definitions. |
| [GitOps deployment](../gitops-deployment/) | Level 7 manifests, overlays and Argo CD applications. |
| [Repository docs](../docs/) | API, deployment and troubleshooting guides. |
| [Tests](../tests/) and [CI](../.github/workflows/ci.yml) | Python unit tests and CI checks. |

## Handbook

- [Product overview](docs/product-overview.md)
- [Project map](docs/project-map.md)
- [Architecture](docs/architecture.md)
- [Engineering standards](docs/engineering-standards.md)
- [Definition of done](docs/definition-of-done.md)
- [Security and data](docs/security-and-data.md)
- [Testing strategy](docs/testing-strategy.md)
- [Runbooks](docs/runbooks.md)
- [Architecture decision records](docs/adr/README.md)
