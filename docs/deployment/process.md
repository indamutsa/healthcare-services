# Run the Kafka producer

The `kafka-producer` service publishes synthetic records directly to the Compose Kafka broker at `kafka:29092`. The Level 1 manager starts the producer, consumer and IBM MQ services together.

```bash
./pipeline-manager.sh --start --level 1
docker compose logs --tail 50 kafka-producer kafka-consumer
```

For a separate foreground producer with a smaller patient pool, run this after starting Level 0:

```bash
docker compose run --build --no-deps \
  -e NUM_PATIENTS=100 -e PRODUCER_RATE=10 kafka-producer
```

Use [Kafka inspection commands](kafka.md) to check topics and offsets. The [REST data generator](../api/data-generation.md) sends events to the gateway and IBM MQ.
