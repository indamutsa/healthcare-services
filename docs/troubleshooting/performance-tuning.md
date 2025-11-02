# Troubleshooting: Performance Tuning

Use this guide when latency or throughput degrades across ingestion, processing, or serving workloads.

## Ingestion (Levels 1-2)
- **Symptom**: Kafka lag increases  
  - Check consumer group status via Kafka UI or `kafkacat`.  
  - Scale ingestion consumers; verify Spark streaming checkpoint health.  
  - Adjust topic retention and partitions if backlog persists.
- **Symptom**: Clinical Gateway API slow  
  - Inspect Prometheus metrics (`http_request_duration_seconds`).  
  - Review Redis and PostgreSQL connections for saturation.

## Processing & Features (Levels 2-3)
- **Symptom**: Spark jobs running long  
  - Analyze Spark UI stages; look for skewed tasks.  
  - Tune executor cores/memory via `spark-defaults.conf`.  
  - Optimize partition sizes and leverage predicate pushdown.
- **Symptom**: Redis latency spikes  
  - Monitor Redis `latency` command.  
  - Ensure feature sync job is batching updates and not flushing all keys at once.

## Training & Serving (Level 4)
- **Symptom**: Kubeflow pipelines timing out  
  - Increase component resource limits; check node availability.  
  - Enable caching for expensive steps.  
  - Investigate MinIO throughput and network policies.
- **Symptom**: KServe latency high  
  - Evaluate autoscaling configuration (HPA/KPA).  
  - Review model resource requests and concurrency settings.  
  - Inspect upstream Redis latency and feature fetch times.

## Observability (Level 6)
- Use Grafana dashboards to correlate CPU/memory usage with workload spikes.
- Set alert thresholds based on SLO budgets and adjust after tuning.

Document all tuning changes in change management and update baselines accordingly.
