# Spark Setup Instructions

Spark powers Level 2 data processing flows. Follow these instructions to operate Spark locally and in production.

## Local Environment
```bash
./pipeline-manager.sh --start --level 2
```
- Spark Master UI: `http://localhost:8080` (open manually)
- Submit jobs using Docker Compose service `spark-submit`

## Configuration
- Structured Streaming jobs checkpoint under `data/checkpoints/`
- Batch jobs output to MinIO `silver/` and `gold/` prefixes
- Great Expectations validations run as part of each job; failures stop promotions

## Production Notes
- Deploy Spark on Kubernetes using Spark Operator managed by ArgoCD
- Enable dynamic allocation and autoscaling
- Integrate with Kubernetes secrets for MinIO and Kafka credentials
- Ship driver/executor logs to OpenSearch for audit

Keep this guide updated as Spark job topology evolves.
