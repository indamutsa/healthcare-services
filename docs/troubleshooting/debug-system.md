# Troubleshooting: System Debugging

This guide provides a structured approach for diagnosing platform issues across levels.

## 1. Gather Context
- Capture incident details: time, affected services, recent changes.
- Run `./pipeline-manager.sh --summary --level all` for snapshot.
- Tag investigation with correlation ID or incident number.

## 2. Check Logs
- Use OpenSearch dashboards or CLI to query logs by service and timeframe.
- For local Compose, tail logs via `./pipeline-manager.sh --logs --level <N>`.
- Focus on error patterns, stack traces, and failed health checks.

## 3. Validate Infrastructure
- Ensure MinIO, PostgreSQL, Redis, and Kafka are healthy.
- Confirm Kubernetes nodes or Docker resources are not exhausted.
- Review ArgoCD sync status for deployment drift.

## 4. Inspect Metrics
- Prometheus: query `up`, latency metrics, and custom application metrics.
- Grafana: review dashboards for anomalies in throughput, errors, or resource usage.
- EvidentlyAI: assess drift metrics if model performance impacted.

## 5. Reproduce Issue
- Use synthetic data generators to replicate problematic scenarios.
- Check feature parity between offline/online stores to rule out data mismatches.

## 6. Determine Scope
- Identify whether issue is isolated to specific level, environment, or dataset.
- Coordinate with responsible team (data engineering, ML, platform).

## 7. Resolve & Verify
- Apply fixes through GitOps or runtime configuration as appropriate.
- Run targeted smoke tests post-fix (see `docs/testing/`).
- Monitor metrics to confirm stability.

## 8. Document Findings
- Update incident ticket with root cause and remediation steps.
- Capture lessons learned and update related runbooks or alerts.

Consistently following this flow reduces mean time to resolution and improves auditability.
