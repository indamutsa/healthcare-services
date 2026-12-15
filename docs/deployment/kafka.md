# Inspect Kafka topics and consumer offsets

Start Level 1 with `./pipeline-manager.sh --start --level 1`. Kafka UI is at http://localhost:8090. The CLI examples run inside the broker container, using the Compose listener.

```bash
docker compose exec kafka kafka-topics --bootstrap-server kafka:29092 --list
docker compose exec kafka kafka-topics --bootstrap-server kafka:29092 \
  --describe --topic patient-vitals
docker compose exec kafka kafka-consumer-groups --bootstrap-server kafka:29092 \
  --describe --group clinical-consumer-group
```

The topics used by the producer and consumer are `patient-vitals`, `lab-results`, `medications` and `adverse-events`. Use the group offsets and lag per partition to check whether the consumer is keeping up.

To inspect the latest offsets across partitions and then sample records:

```bash
docker compose exec kafka kafka-run-class kafka.tools.GetOffsetShell \
  --broker-list kafka:29092 --topic patient-vitals --time -1
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server kafka:29092 --topic patient-vitals \
  --from-beginning --max-messages 10
```

An end offset is the next offset for a partition. Retention can remove older records, so the end offset alone gives no retained record count. Omit `--from-beginning` to follow newly arriving records.

The Kafka consumer writes batches to MinIO under `clinical-mlops/raw/`. Within the bucket it converts topic hyphens to underscores. See [the dashboard guide](../debug-ui/access-guide.md) for the corresponding object check.
