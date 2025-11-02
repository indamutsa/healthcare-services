# Lab Processor API

The Lab Processor service normalizes laboratory results, enriches measurement units, and streams validated data into Kafka. It can operate in batch or streaming mode depending on the active compose profile.

## Base URL
`http://localhost:8002/api/v1`

## Endpoints
### `POST /lab-results`
- **Purpose**: Submit single lab measurement payloads.
- **Request Body**:
```json
{
  "patient_id": "P-12345",
  "test_code": "LIPID",
  "value": 180,
  "unit": "mg/dL",
  "collected_at": "2025-01-30T07:15:00Z",
  "metadata": {
    "lab": "Central Lab",
    "site_id": "S-100"
  }
}
```
- **Response**: `202 Accepted` with correlation ID.
- **Processing**: Applies validation rules, persists to MinIO bronze partition `lab_results/`, publishes to Kafka topic `lab-results`.

### `POST /lab-batch`
- **Purpose**: Submit ZIP files or NDJSON payloads containing multiple lab records.
- **Headers**: `Content-Type: application/zip` or `application/x-ndjson`.
- **Response**: `202 Accepted` and asynchronous job ID.
- **Processing**: Splits payload into individual events, validates, and streams to Kafka.

### `GET /health`
- Liveness and readiness probe.

### `GET /metrics`
- Prometheus metrics: validation latency, rejection rate, Kafka publish rate.

## Validation Outcomes
- Valid records → Kafka `lab-results` → Bronze storage with DVC commit message referencing batch ID.
- Invalid records → Kafka `dlq-lab` with failure reason and schema version.

Consult `docs/runbooks/automated-retraining.md` when lab data triggers retraining workflows.
