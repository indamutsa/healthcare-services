# Kafka Deployment Notes

Kafka underpins Level 1 and 2 workflows. This guide covers configuration and operational considerations.

## Deployment Modes
- **Local Compose** – Single broker with Zookeeper for development, started via `pipeline-manager.sh --start --level 1`.
- **Production** – Multi-broker cluster managed through Kubernetes and GitOps (Helm charts synced by ArgoCD).

## Configuration Highlights
- Default retention: 24 hours (`clinical-events`, `lab-results`, `adverse-events`), 7 days for dead-letter topics.
- Min replicaton factor ≥2 in production; use Rack Awareness when available.
- TLS + SASL authentication enforced in regulated environments.

## Monitoring
- Use Kafka Exporter metrics scraped by Prometheus for consumer lag.
- Kafka UI (`http://localhost:8090`) provides manual inspection; open the browser manually when needed.
- Alert on consumer lag >5 minutes and on broker disk utilization >80%.

## Maintenance
- Rotate topics through schema migrations using compatibility checks in Schema Registry (planned in Level 8).
- Perform rolling upgrades coordinated with ArgoCD and monitor Zookeeper election times.

Update this guide as Kafka settings evolve or when additional tooling is introduced.
