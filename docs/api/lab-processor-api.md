# Lab Results Processor

The Lab Results Processor consumes messages from IBM MQ. It listens to `CLINICAL.LAB.RESULTS`, other clinical event queues, the priority and default queues, and the dead-letter and backout queues. The local Compose service publishes its Spring Boot health endpoint on port `8083`.

```bash
curl -fsS http://localhost:8083/actuator/health
docker compose logs --tail 50 lab-results-processor
```

Send events through the [Clinical Data Gateway](clinical-gateway-api.md). Inspect the consumer logs to confirm which queue handled a message.
