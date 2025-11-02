# Synthetic Data Generation

The data generation utilities seed Kafka topics and MinIO partitions with realistic clinical trial data. Use them for demos, integration tests, and local development without handling PHI.

## CLI Entry Point
```bash
./operations/generate-data.sh --scenario baseline --records 5000
```
- `--scenario`: `baseline`, `adverse-events`, or `lab-stress`.
- `--records`: Number of payloads to emit per topic.
- `--level`: Optional level override if you only need specific services running.

## What Gets Produced
| Scenario | Topics | Notes |
| -------- | ------ | ----- |
| `baseline` | `clinical-events`, `lab-results` | Evenly distributed visit events and lab metrics |
| `adverse-events` | `clinical-events`, `adverse-events` | Spikes severity to exercise alerting |
| `lab-stress` | `lab-results` | High volume to benchmark Spark + Redis sync |

## Data Contracts
- Payloads follow the schemas used by Level 1 ingestion services.
- Each batch writes to MinIO bronze and triggers DVC commits with tags of the form `demo/<scenario>/<timestamp>`.
- Synthetic records flag `metadata.synthetic = true` so they are excluded from production analytics.

## Operational Safety
- Always run against non-production environments.
- Clean up by executing `./pipeline-manager.sh --clean --level all` if you want to drop generated volumes.

Update scenarios and schema references here whenever new demo flows are added.
