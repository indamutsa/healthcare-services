# Clinical Data Gateway API

The gateway listens on host port `8082` in Compose. A locally started Spring Boot process uses port `8080` by default and requires access to the configured IBM MQ broker.

```bash
./pipeline-manager.sh --start --level 1
curl -fsS http://localhost:8082/actuator/health
curl -fsS http://localhost:8082/api/clinical/health
curl -fsS http://localhost:8082/api/clinical/stats
```

| Endpoint | Purpose |
| --- | --- |
| `POST /api/clinical/data` | Validate a clinical payload and enqueue it in IBM MQ. |
| `POST /api/clinical/validate` | Validate a clinical payload without sending it. |
| `GET /api/clinical/health` | Read gateway health information. |
| `GET /api/clinical/stats` | Read processing and queue statistics. |

Vitals, lab results, adverse events and demographics route to their configured queues. Critical records use the priority queue. Send synthetic payloads with the [generator](data-generation.md) and inspect the [consumer](lab-processor-api.md) logs.

For local Java development, run the following from the repository root:

```bash
cd applications/clinical-data-gateway
mvn dependency:go-offline
mvn spring-boot:run
```
