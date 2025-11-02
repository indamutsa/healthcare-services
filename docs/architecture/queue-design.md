# Queue & Topic Design

This guide describes the messaging topology that underpins Levels 1 and 2 of the platform. It reflects the Kafka-focused pipeline referenced in `.codex/AGENTS.md` and complements the IBM MQ bridge.

## Source Inputs
- **IBM MQ → Kafka Bridge**
  - `MQ.CLINICAL.DATA` → Kafka `clinical-events`
  - `MQ.LAB.RESULTS` → Kafka `lab-results`
- **Clinical Gateway REST API** pushes JSON payloads directly to Kafka.
- **Lab Processor** validates and enriches lab results before publishing downstream.

## Kafka Topics
| Topic | Producer | Consumer | Purpose |
|-------|----------|----------|---------|
| `clinical-events` | Clinical Gateway, MQ bridge | Bronze writer, alert rules | Trial participant events |
| `lab-results` | Lab Processor, MQ bridge | Bronze writer, quality checks | Lab measurements and metadata |
| `adverse-events` | Clinical Gateway | Bronze writer, incident workflows | Immediate escalation events |
| `dlq-clinical` | Bronze writer | Runbooks via `docs/troubleshooting/` | Schema or validation failures |
| `dlq-lab` | Bronze writer | Runbooks via `docs/troubleshooting/` | Lab ingestion failures |

## Processing Contracts
- All messages carry a `correlation_id` and `trace_id` for lineage.
- Schemas are versioned and validated with Great Expectations before persistence.
- Bronze writer persists raw payloads to MinIO and tags each batch with a DVC commit hash.

## Capacity & Scaling
- Kafka brokers use storage-tiered retention: 24 hours for hot topics, 7 days for DLQs.
- Producers support back-pressure via acknowledgements; consumers run in Spark structured streaming with checkpointing.
- Redis caches maintain derived views for low-latency queries at later levels.

Update this document if topics, retention policies, or routing rules change.
