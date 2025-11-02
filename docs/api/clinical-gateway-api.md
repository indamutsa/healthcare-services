# Clinical Gateway API

The Clinical Gateway ingests trial events from external partners. All endpoints require JWT authentication and publish payloads to Kafka topics defined in `docs/architecture/queue-design.md`.

## Base URL
`http://localhost:8001/api/v1`

## Authentication
- `Authorization: Bearer <token>`
- Tokens issued by the platform IAM service (Level 7) with 1 hour TTL.

## Endpoints
### `POST /clinical-data`
- **Description**: Accepts core clinical event payloads.
- **Request Body**:
```json
{
  "patient_id": "P-12345",
  "site_id": "S-100",
  "event_type": "VISIT",
  "payload": { "bp_systolic": 120, "bp_diastolic": 78 },
  "event_timestamp": "2025-01-30T12:45:00Z"
}
```
- **Response**: `202 Accepted` with correlation ID.
- **Side Effects**: Publishes to Kafka topic `clinical-events`, persists to MinIO bronze, records DVC lineage entry.

### `POST /adverse-events`
- **Description**: Registers adverse events requiring rapid follow-up.
- **Request Body**: Same schema as clinical events plus severity field.
- **Response**: `202 Accepted`.
- **Routing**: Kafka topic `adverse-events`, immediate alert for on-call team.

### `GET /health`
- Health probe used by orchestration and `pipeline-manager.sh --health-check`.

### `GET /metrics`
- Exposes Prometheus metrics (request rate, error rate, Kafka publish latency).

## Validation & Error Handling
- Schemas validated via Great Expectations before being written to bronze storage.
- Invalid payloads rerouted to `dlq-clinical` with detailed error metadata for follow-up.

Update this document when endpoint contracts change or new validation rules are added.
