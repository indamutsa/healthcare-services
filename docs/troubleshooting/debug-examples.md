# Debugging examples

## Trace slow or missing Kafka ingestion

```bash
./pipeline-manager.sh --debug-level 4 --level 1
docker compose logs --tail 50 kafka-producer kafka-consumer
docker compose exec kafka kafka-consumer-groups --bootstrap-server kafka:29092 \
  --describe --group clinical-consumer-group
```

If offsets advance but no objects appear, check the consumer's flush messages and the UTC partition in MinIO.

## Inspect a failed container

```bash
docker compose ps -a
docker compose logs --tail 100 model-serving
docker compose stats --no-stream
```

An exited training or init task can be expected. Inspect its exit status and logs for the result. For a failed long-running service, check its dependencies and the [common issues](common-issues.md) before restarting it.

## Inspect missing metrics or logs

```bash
./pipeline-manager.sh --debug-level 6 --level 6
curl -fsS http://localhost:9090/-/healthy
curl -fsS http://localhost:9200/_cluster/health
docker compose logs --tail 50 filebeat data-prepper
```

Check the Prometheus targets at http://localhost:9090/targets. In OpenSearch Dashboards, select a time range that covers the container logs and inspect the `logs-*` index pattern.
