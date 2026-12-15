# Bronze and Silver storage on MinIO

**Status** Accepted  
**Date** 2026-12-15 (recorded retroactively)

## Context

Raw events need a replayable landing location and downstream jobs need typed data with stable paths.

## Decision

Write raw Kafka batches as Bronze JSON in MinIO. Use Spark for Silver Parquet. Stream vitals and adverse events directly from Kafka. Build lab and medication partitions from Bronze in batch. Publish derived offline features under the same lake bucket.

## Consequences

Bronze supports replay and inspection. Changes to time, partition fields or payload schema affect later jobs. Streaming checkpoints are separate state and must survive routine recovery.

## Evidence

[Kafka object writer](../../../applications/kafka-consumer/s3_writer.py), [Spark jobs](../../../applications/spark-processor/jobs/), [feature pipeline](../../../applications/feature-engineering/pipeline.py).
