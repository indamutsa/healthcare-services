# Pipeline diagnostics

Run `./pipeline-manager.sh --debug-level N --level L` from the repository root. `N` controls diagnostic depth and runs checks from 0 through `N`. `L` is the stack level for management and information flags. Diagnostic output can include probes for services that have not been started.

| Debug level | Checks |
| --- | --- |
| 0 | Host and Compose status |
| 1 | Infrastructure and application health |
| 2 | Container, CPU, memory and disk usage |
| 3 | Published ports and network connectivity |
| 4 | Kafka, Spark and data flow |
| 5 | Performance metrics and system load |
| 6 | Prometheus, Grafana and OpenSearch services |

The manager sources [debug-final.sh](../../scripts/debug-monitoring/debug-final.sh). Some probes skip checks when their command or container is unavailable. Use `docker compose ps -a` and the [service logs](debug-examples.md) to confirm individual results.
