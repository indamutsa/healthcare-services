# Level 1: Data Ingestion - Comprehensive Testing Guide

**Date**: 2025-10-31
**Status**: ⚠️ SERVICES NOT YET DEPLOYED (Manual Kafka Testing Available)
**Level**: 1 - Data Ingestion Layer

---

## Table of Contents

1. [Current Status](#current-status)
2. [Quick Start (Manual Testing)](#quick-start-manual-testing)
3. [Kafka Topics & Messaging](#kafka-topics--messaging)
4. [Clinical Data Gateway (Future)](#clinical-data-gateway-future)
5. [Lab Results Processor (Future)](#lab-results-processor-future)
6. [Data Flow Visualization](#data-flow-visualization)
7. [Monitoring & Metrics](#monitoring--metrics)
8. [Troubleshooting](#troubleshooting)

---

## Current Status

### ⚠️ Implementation Status

**Level 1 Services**:
| Service | Application Exists | Docker Compose | Status |
|---------|-------------------|----------------|--------|
| `kafka-producer` | ✅ Yes | ❌ Not Defined | Not Running |
| `kafka-consumer` | ✅ Yes | ❌ Not Defined | Not Running |
| `clinical-data-gateway` | ✅ Yes | ❌ Not Defined | Not Running |
| `lab-results-processor` | ✅ Yes | ❌ Not Defined | Not Running |
| `clinical-mq` (IBM MQ) | ⚠️ Partial | ❌ Not Defined | Not Running |
| `clinical-data-generator` | ⚠️ Partial | ❌ Not Defined | Not Running |

**What's Available**:
- ✅ Level 0 Infrastructure (Kafka, MinIO, PostgreSQL, Redis)
- ✅ Kafka broker fully operational
- ✅ Application source code exists
- ✅ Manual Kafka testing possible
- ❌ Automated services not yet deployed

**What This Guide Covers**:
1. **Manual Testing**: How to test data ingestion using Kafka directly
2. **Future State**: What Level 1 will look like when fully deployed
3. **Data Flow**: How clinical data moves through the system
4. **API Documentation**: Endpoints that will be available

---

## Quick Start (Manual Testing)

Since Level 1 services aren't deployed yet, we can manually test the data ingestion flow using Kafka.

### Prerequisites

Level 0 must be running:
```bash
./pipeline-manager.sh -s --level 0
```

**Expected**: 8/8 infrastructure services running

### Create Kafka Topics

```bash
# Create clinical events topic
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --create \
  --topic clinical-events \
  --partitions 3 \
  --replication-factor 1

# Create lab results topic
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --create \
  --topic lab-results \
  --partitions 3 \
  --replication-factor 1

# Create adverse events topic
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --create \
  --topic adverse-events \
  --partitions 2 \
  --replication-factor 1

# Create DLQ topics
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --create \
  --topic dlq-clinical \
  --partitions 1 \
  --replication-factor 1

docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --create \
  --topic dlq-lab \
  --partitions 1 \
  --replication-factor 1
```

### Verify Topics

```bash
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --list
```

**Expected Output**:
```
adverse-events
clinical-events
dlq-clinical
dlq-lab
lab-results
```

---

## Kafka Topics & Messaging

### Topic Architecture

| Topic | Purpose | Partitions | Schema |
|-------|---------|------------|--------|
| `clinical-events` | Patient visits, vitals, assessments | 3 | Clinical Event Schema |
| `lab-results` | Laboratory test results | 3 | Lab Results Schema |
| `adverse-events` | Adverse event reporting | 2 | Adverse Event Schema |
| `dlq-clinical` | Dead letter queue for failed clinical events | 1 | Original + Error Info |
| `dlq-lab` | Dead letter queue for failed lab results | 1 | Original + Error Info |

### Data Schemas

#### Clinical Event Schema

```json
{
  "patient_id": "PT00001",
  "site_id": "SITE_001",
  "visit_date": "2025-10-31",
  "event_type": "screening|baseline|follow_up|early_termination",
  "vitals": {
    "blood_pressure": "120/80",
    "heart_rate": 72,
    "temperature": 98.6,
    "respiratory_rate": 16,
    "oxygen_saturation": 98
  },
  "medications": [
    {
      "name": "Drug A",
      "dose": "10mg",
      "route": "oral",
      "frequency": "daily"
    }
  ],
  "assessments": {
    "pain_score": 2,
    "mobility_score": 8,
    "cognitive_score": 28
  },
  "timestamp": "2025-10-31T17:30:00Z",
  "correlation_id": "evt_12345",
  "source": "clinical_gateway"
}
```

#### Lab Results Schema

```json
{
  "patient_id": "PT00001",
  "site_id": "SITE_001",
  "test_type": "complete_blood_count|metabolic_panel|lipid_panel",
  "results": {
    "wbc": 7.5,
    "rbc": 4.8,
    "hemoglobin": 14.2,
    "hematocrit": 42.1,
    "platelet_count": 250
  },
  "reference_ranges": {
    "wbc": "4.5-11.0",
    "rbc": "4.5-5.9",
    "hemoglobin": "13.5-17.5"
  },
  "collected_at": "2025-10-31T08:00:00Z",
  "processed_at": "2025-10-31T10:15:00Z",
  "lab_id": "LAB_001",
  "technician_id": "TECH_042",
  "correlation_id": "lab_67890",
  "source": "lab_processor"
}
```

#### Adverse Event Schema

```json
{
  "patient_id": "PT00001",
  "site_id": "SITE_001",
  "event_id": "AE_12345",
  "event_type": "mild|moderate|severe|life_threatening",
  "description": "Headache reported by patient",
  "onset_date": "2025-10-30",
  "resolution_date": null,
  "severity": "mild",
  "relationship_to_drug": "possibly_related|probably_related|unrelated",
  "action_taken": "none|dose_reduced|drug_discontinued",
  "outcome": "ongoing|recovered|recovered_with_sequelae",
  "reported_at": "2025-10-31T09:00:00Z",
  "reporter_id": "NURSE_015",
  "correlation_id": "ae_54321"
}
```

### Manual Data Production

#### Produce Clinical Events

```bash
# Create a test clinical event file
cat > clinical_event.json <<'EOF'
{
  "patient_id": "PT00001",
  "site_id": "SITE_001",
  "visit_date": "2025-10-31",
  "event_type": "screening",
  "vitals": {
    "blood_pressure": "120/80",
    "heart_rate": 72,
    "temperature": 98.6
  },
  "timestamp": "2025-10-31T17:30:00Z",
  "correlation_id": "evt_test_001"
}
EOF

# Produce to Kafka
cat clinical_event.json | docker compose exec -T kafka \
  kafka-console-producer \
  --bootstrap-server localhost:9092 \
  --topic clinical-events
```

#### Produce Lab Results

```bash
# Create test lab result
cat > lab_result.json <<'EOF'
{
  "patient_id": "PT00001",
  "test_type": "complete_blood_count",
  "results": {
    "wbc": 7.5,
    "rbc": 4.8,
    "hemoglobin": 14.2,
    "hematocrit": 42.1
  },
  "collected_at": "2025-10-31T08:00:00Z",
  "processed_at": "2025-10-31T10:15:00Z"
}
EOF

# Produce to Kafka
cat lab_result.json | docker compose exec -T kafka \
  kafka-console-producer \
  --bootstrap-server localhost:9092 \
  --topic lab-results
```

#### Batch Production

```bash
# Produce multiple events at once
cat <<'EOF' | docker compose exec -T kafka kafka-console-producer --bootstrap-server localhost:9092 --topic clinical-events
{"patient_id":"PT00001","site_id":"SITE_001","visit_date":"2025-10-31","event_type":"screening","vitals":{"blood_pressure":"120/80","heart_rate":72},"timestamp":"2025-10-31T17:30:00Z"}
{"patient_id":"PT00002","site_id":"SITE_001","visit_date":"2025-10-31","event_type":"baseline","vitals":{"blood_pressure":"118/78","heart_rate":68},"timestamp":"2025-10-31T17:31:00Z"}
{"patient_id":"PT00003","site_id":"SITE_002","visit_date":"2025-10-31","event_type":"follow_up","vitals":{"blood_pressure":"125/82","heart_rate":75},"timestamp":"2025-10-31T17:32:00Z"}
EOF
```

### Manual Data Consumption

#### Consume from Beginning

```bash
# Consume all clinical events
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic clinical-events \
  --from-beginning

# Press Ctrl+C to stop
```

#### Consume with Metadata

```bash
# Show key, timestamp, and partition
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic clinical-events \
  --from-beginning \
  --property print.key=true \
  --property print.timestamp=true \
  --property print.partition=true

# Press Ctrl+C to stop
```

#### Consume Latest Messages Only

```bash
# Watch for new messages in real-time
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic clinical-events \
  --property print.timestamp=true
```

**Keep this running in a separate terminal to watch live data flow**

#### Consume Specific Number of Messages

```bash
# Get latest 10 messages
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic clinical-events \
  --max-messages 10 \
  --from-beginning
```

### Using Kafka UI

The Kafka UI provides a visual interface for managing topics and viewing messages.

**Access**: http://localhost:8090

#### View Topics
1. Navigate to **Topics**
2. See list of all topics with message counts
3. Click on a topic name to view details

#### Browse Messages
1. Click on a topic (e.g., `clinical-events`)
2. Click **Messages** tab
3. View messages in JSON format
4. Filter by partition, offset, or timestamp

#### Monitor Consumer Groups
1. Click **Consumers** tab
2. View consumer groups (when Level 1 services run)
3. Check lag (messages behind)
4. See which consumers are connected

---

## Clinical Data Gateway (Future)

### Overview

When fully deployed, the Clinical Data Gateway will provide a REST API for clinical data ingestion.

**Technology**: FastAPI (Python 3.11+)
**Port**: 8001
**Base URL**: `http://localhost:8001`

### API Endpoints (Future)

#### Submit Clinical Event

```http
POST /api/v1/clinical-data
Content-Type: application/json

{
  "patient_id": "PT00001",
  "site_id": "SITE_001",
  "visit_date": "2025-10-31",
  "event_type": "screening",
  "vitals": {
    "blood_pressure": "120/80",
    "heart_rate": 72,
    "temperature": 98.6
  }
}
```

**Response**:
```json
{
  "status": "accepted",
  "correlation_id": "evt_abc123",
  "message": "Clinical data submitted successfully",
  "kafka_topic": "clinical-events",
  "partition": 1,
  "offset": 42
}
```

#### Submit Adverse Event

```http
POST /api/v1/adverse-events
Content-Type: application/json

{
  "patient_id": "PT00001",
  "event_type": "moderate",
  "description": "Patient reported mild headache",
  "onset_date": "2025-10-30"
}
```

#### Health Check

```http
GET /health
```

**Response**:
```json
{
  "status": "healthy",
  "kafka_connected": true,
  "version": "1.0.0",
  "uptime_seconds": 3600
}
```

#### Metrics

```http
GET /metrics
```

**Response**: Prometheus-format metrics

### Testing the Gateway (Once Deployed)

#### Using cURL

```bash
# Submit clinical data
curl -X POST http://localhost:8001/api/v1/clinical-data \
  -H "Content-Type: application/json" \
  -d '{
    "patient_id": "PT00001",
    "site_id": "SITE_001",
    "visit_date": "2025-10-31",
    "event_type": "screening",
    "vitals": {
      "blood_pressure": "120/80",
      "heart_rate": 72,
      "temperature": 98.6
    }
  }'

# Check health
curl http://localhost:8001/health

# Get metrics
curl http://localhost:8001/metrics
```

#### Using Python

```python
import requests
import json

# Gateway URL
gateway_url = "http://localhost:8001"

# Clinical event payload
clinical_event = {
    "patient_id": "PT00042",
    "site_id": "SITE_003",
    "visit_date": "2025-10-31",
    "event_type": "baseline",
    "vitals": {
        "blood_pressure": "122/78",
        "heart_rate": 70,
        "temperature": 98.5
    }
}

# Submit event
response = requests.post(
    f"{gateway_url}/api/v1/clinical-data",
    json=clinical_event,
    headers={"Content-Type": "application/json"}
)

print(f"Status: {response.status_code}")
print(f"Response: {response.json()}")
```

---

## Lab Results Processor (Future)

### Overview

When deployed, the Lab Results Processor will handle laboratory test result ingestion and validation.

**Technology**: FastAPI (Python 3.11+)
**Port**: 8002
**Base URL**: `http://localhost:8002`

### API Endpoints (Future)

#### Submit Lab Results

```http
POST /api/v1/lab-results
Content-Type: application/json

{
  "patient_id": "PT00001",
  "test_type": "complete_blood_count",
  "results": {
    "wbc": 7.5,
    "rbc": 4.8,
    "hemoglobin": 14.2
  },
  "collected_at": "2025-10-31T08:00:00Z"
}
```

**Response**:
```json
{
  "status": "accepted",
  "correlation_id": "lab_xyz789",
  "validation_status": "passed",
  "kafka_topic": "lab-results",
  "warnings": []
}
```

#### Batch Submit

```http
POST /api/v1/lab-results/batch
Content-Type: application/json

{
  "results": [
    {
      "patient_id": "PT00001",
      "test_type": "complete_blood_count",
      "results": {...}
    },
    {
      "patient_id": "PT00002",
      "test_type": "metabolic_panel",
      "results": {...}
    }
  ]
}
```

### Testing (Once Deployed)

```bash
# Submit lab result
curl -X POST http://localhost:8002/api/v1/lab-results \
  -H "Content-Type: application/json" \
  -d '{
    "patient_id": "PT00001",
    "test_type": "complete_blood_count",
    "results": {
      "wbc": 7.5,
      "rbc": 4.8,
      "hemoglobin": 14.2
    },
    "collected_at": "2025-10-31T08:00:00Z"
  }'
```

---

## Data Flow Visualization

### Current Manual Flow

```
┌─────────────────────────────────────────────────────────────┐
│                   Manual Testing (Current)                  │
└─────────────────────────────────────────────────────────────┘

Developer/Tester
    │
    ▼
kafka-console-producer
    │
    ▼
┌────────────────┐
│  Kafka Topics  │
│  - clinical-   │
│    events      │
│  - lab-results │
│  - adverse-    │
│    events      │
└────────┬───────┘
         │
         ▼
kafka-console-consumer
    │
    ▼
Terminal Output / Kafka UI
```

### Future Automated Flow

```
┌─────────────────────────────────────────────────────────────┐
│              Automated Pipeline (Future)                    │
└─────────────────────────────────────────────────────────────┘

Clinical Sites / Lab Systems
    │
    ▼
┌──────────────────────────────────┐
│   Clinical Data Gateway (8001)   │
│   Lab Results Processor (8002)   │
│   - REST API                     │
│   - JSON validation              │
│   - Authentication               │
│   - Correlation IDs              │
└────────────┬─────────────────────┘
             │
             ▼ (produce messages)
┌────────────────────────────────┐
│      Kafka Broker (9092)       │
│  - clinical-events (3 part)    │
│  - lab-results (3 part)        │
│  - adverse-events (2 part)     │
└────────────┬───────────────────┘
             │
             ▼ (consume messages)
┌────────────────────────────────┐
│     Kafka Consumer Service     │
│  - Batch processing            │
│  - Schema validation           │
│  - Dead letter queue handling  │
└────────────┬───────────────────┘
             │
             ▼ (write to storage)
┌────────────────────────────────┐
│     MinIO Bronze Layer         │
│  /clinical-mlops/bronze/       │
│  - clinical_events.parquet     │
│  - lab_results.parquet         │
│  - adverse_events.parquet      │
└────────────────────────────────┘
```

---

## Monitoring & Metrics

### Kafka Monitoring

#### Topic Statistics

```bash
# Get topic details
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic clinical-events
```

**Output Shows**:
- Partition count
- Replication factor
- Leader assignments
- In-Sync Replicas (ISR)

#### Get Message Counts

```bash
# Get high water mark (total messages)
docker compose exec kafka kafka-run-class kafka.tools.GetOffsetShell \
  --broker-list localhost:9092 \
  --topic clinical-events
```

**Example Output**:
```
clinical-events:0:15
clinical-events:1:12
clinical-events:2:18
```
*Partition 0 has 15 messages, partition 1 has 12, partition 2 has 18*

#### Consumer Group Lag

Once consumers are running:

```bash
# List consumer groups
docker compose exec kafka kafka-consumer-groups \
  --bootstrap-server localhost:9092 \
  --list

# Describe group (shows lag)
docker compose exec kafka kafka-consumer-groups \
  --bootstrap-server localhost:9092 \
  --group clinical-consumers \
  --describe
```

**Output Shows**:
- Current offset
- Log end offset
- Lag (messages behind)
- Consumer ID
- Client host

### Kafka UI Monitoring

**Access**: http://localhost:8090

#### View Real-Time Metrics
1. Navigate to **Topics**
2. Select a topic
3. View:
   - Messages per second
   - Total message count
   - Partition distribution
   - Consumer lag

#### Live Message Stream
1. Select topic
2. Click **Messages**
3. Enable **Live Mode** (auto-refresh)
4. Watch messages arrive in real-time

### Gateway Metrics (Future)

Once deployed, access Prometheus metrics:

```bash
# Gateway metrics
curl http://localhost:8001/metrics

# Lab processor metrics
curl http://localhost:8002/metrics
```

**Metrics Include**:
- `http_requests_total` - Total API requests
- `http_request_duration_seconds` - Request latency
- `kafka_messages_produced_total` - Messages sent to Kafka
- `kafka_producer_errors_total` - Production failures
- `validation_errors_total` - Schema validation failures

---

## Troubleshooting

### Common Issues

#### 1. Cannot Create Topics

**Symptoms**: Topic creation fails

**Solution**:
```bash
# Check Kafka is running
docker compose ps kafka

# Check Kafka logs
docker compose logs kafka | tail -50

# Verify Zookeeper connection
docker compose exec kafka kafka-broker-api-versions \
  --bootstrap-server localhost:9092
```

#### 2. Messages Not Appearing

**Symptoms**: Producer succeeds but consumer sees no messages

**Solutions**:
```bash
# Verify topic exists
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --list

# Check topic has messages
docker compose exec kafka kafka-run-class kafka.tools.GetOffsetShell \
  --broker-list localhost:9092 \
  --topic clinical-events

# Try consuming from beginning
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic clinical-events \
  --from-beginning \
  --max-messages 1
```

#### 3. Kafka UI Not Showing Topics

**Symptoms**: Kafka UI is blank or shows no topics

**Solution**:
```bash
# Restart Kafka UI
docker compose restart kafka-ui

# Check Kafka UI logs
docker compose logs kafka-ui

# Verify Kafka UI can reach Kafka
docker compose exec kafka-ui ping kafka
```

#### 4. JSON Parsing Errors

**Symptoms**: Consumer shows malformed JSON

**Solution**:
- Validate JSON before producing:
```bash
# Use jq to validate
echo '{"patient_id":"PT001"}' | jq .

# Produce validated JSON
echo '{"patient_id":"PT001","site_id":"SITE_001"}' | jq -c . | \
  docker compose exec -T kafka kafka-console-producer \
  --bootstrap-server localhost:9092 \
  --topic clinical-events
```

#### 5. Topic Already Exists Error

**Symptoms**: Cannot recreate topic

**Solution**:
```bash
# Delete topic first
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --delete \
  --topic clinical-events

# Wait a few seconds, then recreate
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --create \
  --topic clinical-events \
  --partitions 3 \
  --replication-factor 1
```

---

## Quick Reference Commands

### Topic Management

```bash
# Create topic
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --create --topic <topic-name> \
  --partitions <N> --replication-factor 1

# List topics
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 --list

# Describe topic
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --describe --topic <topic-name>

# Delete topic
docker compose exec kafka kafka-topics \
  --bootstrap-server localhost:9092 \
  --delete --topic <topic-name>
```

### Message Production

```bash
# Interactive producer
docker compose exec kafka kafka-console-producer \
  --bootstrap-server localhost:9092 \
  --topic <topic-name>

# From file
cat data.json | docker compose exec -T kafka \
  kafka-console-producer \
  --bootstrap-server localhost:9092 \
  --topic <topic-name>
```

### Message Consumption

```bash
# From beginning
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic <topic-name> \
  --from-beginning

# Latest only
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic <topic-name>

# With metadata
docker compose exec kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic <topic-name> \
  --from-beginning \
  --property print.key=true \
  --property print.timestamp=true
```

### Monitoring

```bash
# Message count
docker compose exec kafka kafka-run-class kafka.tools.GetOffsetShell \
  --broker-list localhost:9092 \
  --topic <topic-name>

# Consumer groups
docker compose exec kafka kafka-consumer-groups \
  --bootstrap-server localhost:9092 --list

# Group lag
docker compose exec kafka kafka-consumer-groups \
  --bootstrap-server localhost:9092 \
  --group <group-name> --describe
```

---

## Sample Test Data

### Complete Clinical Event

```json
{
  "patient_id": "PT00042",
  "site_id": "SITE_003",
  "visit_date": "2025-10-31",
  "visit_type": "baseline",
  "event_type": "baseline",
  "demographics": {
    "age": 45,
    "gender": "F",
    "ethnicity": "Hispanic",
    "weight_kg": 68.5,
    "height_cm": 165
  },
  "vitals": {
    "blood_pressure": "122/78",
    "heart_rate": 70,
    "temperature": 98.5,
    "respiratory_rate": 16,
    "oxygen_saturation": 98,
    "weight": 68.5,
    "bmi": 25.2
  },
  "medications": [
    {
      "name": "Metformin",
      "dose": "500mg",
      "route": "oral",
      "frequency": "twice_daily",
      "start_date": "2025-10-01"
    }
  ],
  "assessments": {
    "pain_score": 1,
    "mobility_score": 9,
    "cognitive_score": 29,
    "quality_of_life_score": 85
  },
  "timestamp": "2025-10-31T14:30:00Z",
  "correlation_id": "evt_baseline_pt00042_001",
  "source": "clinical_gateway",
  "version": "1.0"
}
```

### Complete Lab Result

```json
{
  "patient_id": "PT00042",
  "site_id": "SITE_003",
  "lab_id": "LAB_CENTRAL_001",
  "test_type": "complete_blood_count",
  "panel": "hematology",
  "results": {
    "wbc": 7.2,
    "rbc": 4.6,
    "hemoglobin": 13.8,
    "hematocrit": 41.5,
    "mcv": 90,
    "mch": 30,
    "mchc": 33,
    "platelet_count": 245,
    "neutrophils_percent": 60,
    "lymphocytes_percent": 30,
    "monocytes_percent": 7,
    "eosinophils_percent": 2,
    "basophils_percent": 1
  },
  "reference_ranges": {
    "wbc": "4.5-11.0",
    "rbc": "4.0-5.5",
    "hemoglobin": "12.0-16.0",
    "hematocrit": "36.0-46.0",
    "platelet_count": "150-400"
  },
  "flags": {
    "wbc": "normal",
    "hemoglobin": "normal",
    "platelet_count": "normal"
  },
  "collected_at": "2025-10-31T08:00:00Z",
  "received_at": "2025-10-31T09:15:00Z",
  "processed_at": "2025-10-31T10:30:00Z",
  "reported_at": "2025-10-31T11:00:00Z",
  "technician_id": "TECH_042",
  "instrument_id": "HEMA_ANALYZER_03",
  "correlation_id": "lab_cbc_pt00042_001",
  "source": "lab_processor",
  "version": "1.0"
}
```

---

## Next Steps

### When Level 1 Is Fully Deployed

Once the services are added to docker-compose.yml:

```bash
# Start Level 1
./pipeline-manager.sh --start --level 1

# Check status
./pipeline-manager.sh -s --level 1

# Health check
./pipeline-manager.sh -h --level 1

# View logs
./pipeline-manager.sh -l --level 1
```

### Data Will Flow Automatically

1. Clinical sites submit data via REST API
2. Gateway validates and produces to Kafka
3. Consumers process messages in batches
4. Data persisted to MinIO Bronze layer
5. Ready for Level 2 (Data Processing)

---

## Summary

### ✅ What's Working Now (Manual Testing)

- ✅ Kafka broker operational
- ✅ Topics can be created
- ✅ Messages can be produced/consumed manually
- ✅ Kafka UI accessible for visualization
- ✅ Data schemas defined and validated

### ⏳ What's Pending (Service Deployment)

- ⏳ Clinical Data Gateway API
- ⏳ Lab Results Processor API
- ⏳ Kafka producer/consumer services
- ⏳ IBM MQ integration
- ⏳ Automated data flow to Bronze layer

### 📊 Testing Capabilities

**Current**:
- Manual message production via CLI
- Manual message consumption via CLI
- Visual monitoring via Kafka UI (http://localhost:8090)
- Topic management and statistics

**Future** (when services deployed):
- REST API testing (cURL, Postman, Python)
- Automated data generation
- End-to-end data flow validation
- Performance benchmarking

---

**Manual Testing Available Now - Full Automation Coming Soon!**

**Report Generated**: 2025-10-31
**Next Level**: Level 2 - Data Processing (Spark)
**Dependencies**: Level 0 ✅ | Level 1 ⚠️ (Manual Mode)
