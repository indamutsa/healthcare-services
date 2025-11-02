# Runbook: Incident Response

**Audience**: SRE, Platform, ML On-Call  
**Scope**: Critical incidents affecting data pipelines, model serving, or compliance controls.

## Initial Response
1. Acknowledge alert and assign incident commander.
2. Categorize severity (P0-P2) based on impact to clinical operations.
3. Start incident bridge and notify stakeholders.

## Stabilize
- Gather current system status via `./pipeline-manager.sh --summary --level all`.
- Check service-level dashboards (Prometheus/Grafana, EvidentlyAI, OpenSearch).
- If necessary, scale down affected services or execute rollback procedures.

## Diagnose
- Review recent deployments and GitOps changes.
- Inspect logs via OpenSearch filtered by correlation ID or DVC hash.
- Validate data integrity using Great Expectations checkpoints.

## Remediate
- Apply fixes through GitOps or temporary patches following change control.
- Confirm health checks succeed and metrics return to normal ranges.
- Document actions taken during call.

## Communication
- Provide regular updates (every 15 minutes for P0/P1).
- Capture timeline of events, decisions, and mitigations.
- Coordinate with compliance if incident impacts regulated data.

## Post-Incident
- Close incident once KPIs stabilize and stakeholders agree.
- Conduct root cause analysis within 48 hours.
- File corrective actions and update relevant runbooks/tests.

Maintain this runbook with evolving tooling, SLAs, and communication channels.
