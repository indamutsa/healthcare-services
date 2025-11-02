# Level 6: Observability Testing Guide

## Table of Contents
- [Overview](#overview)
- [Current Status](#current-status)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Component Testing](#component-testing)
  - [Prometheus](#prometheus)
  - [Grafana](#grafana)
  - [EvidentlyAI](#evidentlyai)
  - [Alertmanager](#alertmanager)
  - [OpenSearch & Filebeat](#opensearch--filebeat)
- [Monitoring Workflows](#monitoring-workflows)
  - [Data Drift Detection](#data-drift-detection)
  - [Model Performance Monitoring](#model-performance-monitoring)
  - [Data Quality Monitoring](#data-quality-monitoring)
  - [System Health Monitoring](#system-health-monitoring)
- [Alert Configuration](#alert-configuration)
- [Dashboards](#dashboards)
- [Resource Limits Verification](#resource-limits-verification)
- [Troubleshooting](#troubleshooting)
- [Quick Reference](#quick-reference)

---

## Overview

**Level 6: Observability** provides comprehensive monitoring, alerting, and drift detection for the Clinical Trials MLOps platform. This level ensures system health, data quality, and model performance are continuously tracked and alerts are triggered when issues arise.

**Key Components**:
- **Prometheus**: Metrics collection and storage
- **Grafana**: Visualization and dashboards
- **EvidentlyAI**: ML-specific monitoring (drift, data quality, model performance)
- **Alertmanager**: Alert routing and management
- **OpenSearch + Filebeat**: Log aggregation and search
- **Monitoring Service**: Custom drift detection and quality checks

**Architecture**:
```
Applications → Metrics (Prometheus) → Grafana Dashboards
            ↓                           ↓
        Predictions → EvidentlyAI → Drift Detection → Alerts
            ↓                           ↓               ↓
          Logs → Filebeat → OpenSearch   Alertmanager → Notifications
                                                        (Slack/PagerDuty)
```

**Key Metrics**:
- **Data Drift**: KS, Chi-square, PSI, EvidentlyAI drift scores
- **Model Performance**: Accuracy, precision, recall, F1, ROC-AUC
- **System Metrics**: Latency, throughput, error rates, resource usage
- **Data Quality**: Missing values, outliers, schema validation
- **Feature Freshness**: Time since last feature update

**Alert Levels**:
- **Warning**: Drift > 0.1, Latency p95 > 500ms, Cache hit < 50%
- **Critical**: Drift > 0.3, Error rate > 5%, Model degradation > 10%

---

## Current Status

### Service Status

| Service | Container Name | Status | Port(s) | Resource Limits |
|---------|---------------|--------|---------|-----------------|
| Prometheus | prometheus | Running | 9090 | 512Mi RAM, 500m CPU, 1Gi ephemeral |
| Grafana | grafana | Running | 3000 | 512Mi RAM, 500m CPU, 1Gi ephemeral |
| Alertmanager | alertmanager | Running | 9093, 9094 | 256Mi RAM, 300m CPU, 512Mi ephemeral |
| EvidentlyAI Service | evidentlyai-service | Running | 8086 | 512Mi RAM, 500m CPU, 1Gi ephemeral |
| Monitoring Service | monitoring-service | Running | 8087 | 512Mi RAM, 500m CPU, 1Gi ephemeral |
| OpenSearch | opensearch | Running | 9200, 9600 | 1Gi RAM, 1000m CPU, 2Gi ephemeral |
| Filebeat | filebeat | Running | - | 256Mi RAM, 200m CPU, 512Mi ephemeral |

### Dashboard Status

Check available Grafana dashboards:
```bash
# List all dashboards
curl -s -u admin:admin http://localhost:3000/api/search?type=dash-db | jq '.[] | {title, uid}'

# Expected dashboards:
# - Clinical MLOps Overview
# - Clinical Data Pipeline
# - Data Quality Monitoring
# - Lab Results Processing
# - Model Performance
# - Prediction Service
# - KServe Performance
# - EvidentlyAI Drift Monitoring
# - ML Pipeline Health
```

### Resource Monitoring

```bash
# Check resource usage
docker stats prometheus grafana alertmanager monitoring-service --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}"

# Expected usage:
# prometheus: ~400Mi/512Mi (78%)
# grafana: ~280Mi/512Mi (55%)
# alertmanager: ~80Mi/256Mi (31%)
# monitoring-service: ~340Mi/512Mi (66%)
```

---

## Prerequisites

Before testing Level 6, ensure:

1. **Level 0-5 Running**: All previous levels operational
2. **Metrics Being Generated**: Applications exposing Prometheus metrics
3. **Predictions Active**: Model serving generating predictions to monitor
4. **Network**: Ports 9090, 3000, 9093, 8086, 8087, 9200 available
5. **Storage**: At least 5GB for metrics and logs

Verify prerequisites:
```bash
# Check previous levels
./pipeline-manager.sh --health-check --level 5

# Check application metrics endpoints
curl http://localhost:8000/metrics | grep -E "^model_"
curl http://localhost:8001/api/v1/health

# Check ports
netstat -tuln | grep -E ':(9090|3000|9093|8086|9200)'
```

---

## Quick Start

### Start Observability (Level 6)
```bash
# Start Level 6 services (includes Level 0-5 dependencies)
./pipeline-manager.sh --start --level 6

# Wait for services to initialize (60-90 seconds)
sleep 90

# Verify services are up
./pipeline-manager.sh --health-check --level 6

# Check service status
docker compose ps prometheus grafana alertmanager monitoring-service
```

### Access Monitoring Consoles
```bash
# Prometheus
open http://localhost:9090

# Grafana (admin/admin)
open http://localhost:3000

# Alertmanager
open http://localhost:9093

# EvidentlyAI Service
curl http://localhost:8086/health

# OpenSearch
open http://localhost:9200/_dashboards (if enabled)
```

### Quick Metrics Check
```bash
# Check Prometheus targets
curl http://localhost:9090/api/v1/targets | jq '.data.activeTargets[] | {job, health, lastError}'

# Check active alerts
curl http://localhost:9090/api/v1/alerts | jq '.data.alerts[] | {alertname, state}'

# Test Grafana API
curl -u admin:admin http://localhost:3000/api/health

# Check EvidentlyAI metrics
curl http://localhost:8086/metrics | grep evidently_
```

---

## Component Testing

### Prometheus

Prometheus collects and stores time-series metrics from all services.

#### 1. Health Checks
```bash
# Basic health check
curl http://localhost:9090/-/healthy
# Expected: Prometheus is Healthy.

# Readiness check
curl http://localhost:9090/-/ready
# Expected: Prometheus is Ready.

# Check configuration
curl http://localhost:9090/api/v1/status/config | jq '.data.yaml' | head -50

# Check flags
curl http://localhost:9090/api/v1/status/flags | jq .
```

#### 2. Targets Monitoring
```bash
# List all scrape targets
curl http://localhost:9090/api/v1/targets | jq '.data.activeTargets[] | {job, instance, health}'

# Expected targets:
# - prometheus (self-monitoring)
# - model-serving
# - clinical-gateway
# - monitoring-service
# - evidentlyai-service
# - node-exporter (if enabled)

# Check unhealthy targets
curl http://localhost:9090/api/v1/targets | jq '.data.activeTargets[] | select(.health != "up")'

# View scrape duration
curl http://localhost:9090/api/v1/targets | jq '.data.activeTargets[] | {job, instance, scrapeInterval, scrapeDuration}'
```

#### 3. Query Metrics
```bash
# Model prediction metrics
curl -g 'http://localhost:9090/api/v1/query?query=model_predictions_total' | jq '.data.result[] | {metric: .metric.model_name, value: .value[1]}'

# Prediction latency (p95)
curl -g 'http://localhost:9090/api/v1/query?query=histogram_quantile(0.95, rate(model_inference_duration_seconds_bucket[5m]))' | jq .

# Error rate
curl -g 'http://localhost:9090/api/v1/query?query=rate(model_predictions_total{status="error"}[5m])' | jq .

# Cache hit rate
curl -g 'http://localhost:9090/api/v1/query?query=redis_cache_hit_rate' | jq .

# Drift score
curl -g 'http://localhost:9090/api/v1/query?query=model_drift_score' | jq .

# Data quality score
curl -g 'http://localhost:9090/api/v1/query?query=data_quality_score' | jq .
```

#### 4. Query Ranges
```bash
# Predictions over last hour
curl -g 'http://localhost:9090/api/v1/query_range?query=rate(model_predictions_total[5m])&start='$(date -d '1 hour ago' -u +%s)'&end='$(date -u +%s)'&step=60s' | jq '.data.result[0].values[-5:]'

# CPU usage trend
curl -g 'http://localhost:9090/api/v1/query_range?query=container_cpu_usage_seconds_total{container="model-serving"}&start='$(date -d '1 hour ago' -u +%s)'&end='$(date -u +%s)'&step=60s' | jq .

# Memory usage trend
curl -g 'http://localhost:9090/api/v1/query_range?query=container_memory_usage_bytes{container="model-serving"}&start='$(date -d '1 hour ago' -u +%s)'&end='$(date -u +%s)'&step=60s' | jq .
```

#### 5. Prometheus UI Navigation
```bash
# Open Prometheus UI
open http://localhost:9090

# Key pages:
# - /graph: Query and graph metrics
# - /targets: Scrape target status
# - /alerts: Active alerts
# - /rules: Recording and alerting rules
# - /config: Current configuration
# - /flags: Startup flags
# - /tsdb-status: Storage statistics

# Example queries in UI:
# - rate(model_predictions_total[5m])
# - histogram_quantile(0.95, rate(model_inference_duration_seconds_bucket[5m]))
# - 100 * (redis_keyspace_hits / (redis_keyspace_hits + redis_keyspace_misses))
# - model_drift_score > 0.1
```

#### 6. TSDB Status
```bash
# Check storage usage
curl http://localhost:9090/api/v1/status/tsdb | jq .

# Query cardinality (number of unique time series)
curl 'http://localhost:9090/api/v1/query?query=count(count by (__name__)({__name__=~".%2B"}))' | jq '.data.result[0].value[1]'

# Check retention
docker compose exec prometheus df -h /prometheus
```

---

### Grafana

Grafana provides visual dashboards for metrics.

#### 1. Health & Configuration
```bash
# Health check
curl http://localhost:3000/api/health
# Expected: {"commit": "...", "database": "ok", "version": "..."}

# Check datasources
curl -u admin:admin http://localhost:3000/api/datasources | jq '.[] | {name, type, url}'

# Expected datasource:
# - Name: Prometheus
# - Type: prometheus
# - URL: http://prometheus:9090

# Test datasource connection
curl -u admin:admin -X POST http://localhost:3000/api/datasources/proxy/1/api/v1/query?query=up | jq .
```

#### 2. Dashboard Management
```bash
# List all dashboards
curl -u admin:admin http://localhost:3000/api/search?type=dash-db | jq '.[] | {id, uid, title, url}'

# Get specific dashboard by UID
curl -u admin:admin http://localhost:3000/api/dashboards/uid/clinical-mlops-overview | jq .

# Export dashboard
curl -u admin:admin http://localhost:3000/api/dashboards/uid/model-performance | jq '.dashboard' > /tmp/dashboard-export.json

# Import dashboard
curl -u admin:admin \
  -X POST http://localhost:3000/api/dashboards/db \
  -H "Content-Type: application/json" \
  -d @/tmp/dashboard-export.json
```

#### 3. Access Dashboards
```bash
# Open Grafana UI
open http://localhost:3000
# Login: admin / admin

# Navigate to dashboards:
# Home → Dashboards → Browse

# Key dashboards:
# 1. Clinical MLOps Overview
open http://localhost:3000/d/clinical-mlops-overview

# 2. Model Performance
open http://localhost:3000/d/model-performance

# 3. EvidentlyAI Drift Monitoring
open http://localhost:3000/d/evidentlyai-drift

# 4. Data Quality Monitoring
open http://localhost:3000/d/data-quality

# 5. Prediction Service
open http://localhost:3000/d/prediction-service
```

#### 4. Query Data via API
```bash
# Query panel data
curl -u admin:admin \
  'http://localhost:3000/api/datasources/proxy/1/api/v1/query_range?query=rate(model_predictions_total[5m])&start='$(date -d '1 hour ago' -u +%s)'&end='$(date -u +%s)'&step=60' | jq .

# Get dashboard snapshot
curl -u admin:admin \
  -X POST http://localhost:3000/api/snapshots \
  -H "Content-Type: application/json" \
  -d '{
    "dashboard": {...},
    "name": "Current State",
    "expires": 3600
  }'
```

#### 5. Alerting (Grafana 8+)
```bash
# List alert rules
curl -u admin:admin http://localhost:3000/api/v1/provisioning/alert-rules | jq '.[] | {title, condition}'

# Get alert instances
curl -u admin:admin http://localhost:3000/api/alertmanager/grafana/api/v2/alerts | jq .

# Test notification channel
curl -u admin:admin \
  -X POST http://localhost:3000/api/alert-notifications/test \
  -H "Content-Type: application/json" \
  -d '{
    "type": "slack",
    "settings": {"url": "https://hooks.slack.com/..."}
  }'
```

---

### EvidentlyAI

EvidentlyAI provides ML-specific monitoring for drift, data quality, and model performance.

#### 1. Service Health
```bash
# Health check
curl http://localhost:8086/health
# Expected: {"status": "healthy", "version": "..."}

# Check configuration
curl http://localhost:8086/config | jq .

# Expected config:
# - data_drift: enabled, threshold 0.15
# - model_drift: enabled, threshold 0.2
# - data_quality: enabled

# View metrics endpoint
curl http://localhost:8086/metrics | grep evidently_
```

#### 2. Data Drift Detection
```bash
# Trigger manual drift check
curl -X POST http://localhost:8086/api/v1/check-drift \
  -H "Content-Type: application/json" \
  -d '{
    "reference_data": "2025-01-01",
    "current_data": "2025-01-15",
    "features": ["age", "systolic_bp", "heart_rate"]
  }' | jq .

# Expected response:
# {
#   "drift_score": 0.12,
#   "drift_detected": false,
#   "feature_drifts": {
#     "age": {"psi": 0.05, "drifted": false},
#     "systolic_bp": {"psi": 0.18, "drifted": true},
#     "heart_rate": {"psi": 0.08, "drifted": false}
#   }
# }

# Check drift scores
curl http://localhost:8086/api/v1/drift-scores | jq .

# View drift history
curl http://localhost:8086/api/v1/drift-history?days=7 | jq .
```

#### 3. Model Drift Detection
```bash
# Check model performance drift
curl -X POST http://localhost:8086/api/v1/check-model-drift \
  -H "Content-Type: application/json" \
  -d '{
    "model_name": "clinical-risk-model",
    "reference_period": "2025-01-01T00:00:00Z",
    "current_period": "2025-01-15T00:00:00Z"
  }' | jq .

# Expected response:
# {
#   "model_drift_detected": false,
#   "performance_degradation": 0.03,
#   "metrics": {
#     "accuracy_change": -0.02,
#     "precision_change": -0.01,
#     "recall_change": -0.03
#   }
# }
```

#### 4. Data Quality Checks
```bash
# Run data quality checks
curl -X POST http://localhost:8086/api/v1/check-data-quality \
  -H "Content-Type: application/json" \
  -d '{
    "dataset": "current_predictions",
    "checks": ["missing_values", "outliers", "range_violations"]
  }' | jq .

# Expected response:
# {
#   "quality_score": 0.95,
#   "issues": [
#     {"check": "missing_values", "feature": "cholesterol", "count": 5},
#     {"check": "outliers", "feature": "age", "count": 2}
#   ]
# }

# View quality trends
curl http://localhost:8086/api/v1/data-quality-trends?days=7 | jq .
```

#### 5. Test Drift Simulation
```bash
# Generate synthetic drift for testing
curl -X POST http://localhost:8086/api/v1/test-drift \
  -H "Content-Type: application/json" \
  -d '{
    "test_type": "data_drift",
    "synthetic_drift": true,
    "drift_magnitude": 0.3
  }' | jq .

# Check if alerts were triggered
sleep 10
curl http://localhost:9090/api/v1/alerts | jq '.data.alerts[] | select(.labels.alertname == "EvidentlyDataDrift")'

# Verify alert in Alertmanager
curl http://localhost:9093/api/v2/alerts | jq '.[] | select(.labels.alertname == "EvidentlyDataDrift")'
```

#### 6. EvidentlyAI Metrics
```bash
# View all EvidentlyAI metrics
curl http://localhost:8086/metrics | grep evidently_

# Key metrics:
# - evidently_data_drift_score
# - evidently_model_drift_score
# - evidently_data_quality_score
# - evidently_feature_drift_<feature_name>
# - evidently_missing_values_count
# - evidently_outliers_count

# Query via Prometheus
curl -g 'http://localhost:9090/api/v1/query?query=evidently_data_drift_score' | jq .
curl -g 'http://localhost:9090/api/v1/query?query=evidently_model_drift_score' | jq .
```

---

### Alertmanager

Alertmanager handles alert routing, grouping, and notifications.

#### 1. Health & Configuration
```bash
# Health check
curl http://localhost:9093/-/healthy
# Expected: OK

# View configuration
curl http://localhost:9093/api/v1/status | jq .

# Check version
curl http://localhost:9093/api/v1/status | jq '.data.versionInfo'
```

#### 2. View Active Alerts
```bash
# List all active alerts
curl http://localhost:9093/api/v2/alerts | jq '.[] | {alertname: .labels.alertname, severity: .labels.severity, state: .status.state}'

# Filter by severity
curl http://localhost:9093/api/v2/alerts | jq '.[] | select(.labels.severity == "critical")'

# Group by alertname
curl http://localhost:9093/api/v2/alerts | jq 'group_by(.labels.alertname) | map({name: .[0].labels.alertname, count: length})'
```

#### 3. Silence Alerts
```bash
# Create silence
curl -X POST http://localhost:9093/api/v2/silences \
  -H "Content-Type: application/json" \
  -d '{
    "matchers": [
      {"name": "alertname", "value": "ModelDriftDetected", "isRegex": false}
    ],
    "startsAt": "'$(date -u +%Y-%m-%dT%H:%M:%SZ)'",
    "endsAt": "'$(date -u -d '+2 hours' +%Y-%m-%dT%H:%M:%SZ)'",
    "createdBy": "admin",
    "comment": "Maintenance window"
  }' | jq .

# List silences
curl http://localhost:9093/api/v2/silences | jq '.[] | {id, createdBy, comment, status}'

# Delete silence
SILENCE_ID="..."
curl -X DELETE http://localhost:9093/api/v2/silence/$SILENCE_ID
```

#### 4. Test Alerts
```bash
# Send test alert
curl -X POST http://localhost:9093/api/v1/alerts \
  -H "Content-Type: application/json" \
  -d '[{
    "labels": {
      "alertname": "TestAlert",
      "severity": "warning",
      "instance": "test"
    },
    "annotations": {
      "summary": "This is a test alert",
      "description": "Testing alerting pipeline"
    }
  }]'

# Verify alert received
sleep 5
curl http://localhost:9093/api/v2/alerts | jq '.[] | select(.labels.alertname == "TestAlert")'
```

#### 5. Notification Status
```bash
# Check receiver status (requires configured receivers)
curl http://localhost:9093/api/v1/status | jq '.data.config.receivers'

# View alert groups
curl http://localhost:9093/api/v2/alerts/groups | jq .

# Check routing tree
docker compose exec alertmanager amtool config routes show
```

#### 6. UI Access
```bash
# Open Alertmanager UI
open http://localhost:9093

# Key pages:
# - /alerts: Active alerts
# - /silences: Active silences
# - /#/status: Configuration status
```

---

### OpenSearch & Filebeat

OpenSearch aggregates logs from all services for centralized search and analysis.

#### 1. OpenSearch Health
```bash
# Check cluster health
curl http://localhost:9200/_cluster/health | jq .

# Expected:
# - status: green or yellow
# - number_of_nodes: 1
# - active_shards > 0

# Check node info
curl http://localhost:9200/_nodes/stats | jq '.nodes[] | {name, indices, os}'

# Check indices
curl http://localhost:9200/_cat/indices?v
```

#### 2. Search Logs
```bash
# Search all logs
curl -X POST http://localhost:9200/filebeat-*/_search \
  -H "Content-Type: application/json" \
  -d '{
    "query": {"match_all": {}},
    "size": 10,
    "sort": [{"@timestamp": "desc"}]
  }' | jq '.hits.hits[] | {timestamp: ._source["@timestamp"], message: ._source.message}'

# Search for errors
curl -X POST http://localhost:9200/filebeat-*/_search \
  -H "Content-Type: application/json" \
  -d '{
    "query": {
      "match": {"log.level": "ERROR"}
    },
    "size": 20,
    "sort": [{"@timestamp": "desc"}]
  }' | jq '.hits.hits[] | {timestamp: ._source["@timestamp"], service: ._source.container.name, message: ._source.message}'

# Search model-serving logs
curl -X POST http://localhost:9200/filebeat-*/_search \
  -H "Content-Type: application/json" \
  -d '{
    "query": {
      "bool": {
        "must": [
          {"match": {"container.name": "model-serving"}},
          {"range": {"@timestamp": {"gte": "now-1h"}}}
        ]
      }
    },
    "size": 50
  }' | jq '.hits.hits[] | {timestamp: ._source["@timestamp"], message: ._source.message}'
```

#### 3. Aggregations
```bash
# Count logs by service
curl -X POST http://localhost:9200/filebeat-*/_search \
  -H "Content-Type: application/json" \
  -d '{
    "size": 0,
    "aggs": {
      "services": {
        "terms": {"field": "container.name.keyword", "size": 20}
      }
    }
  }' | jq '.aggregations.services.buckets[] | {service: .key, count: .doc_count}'

# Count errors by severity
curl -X POST http://localhost:9200/filebeat-*/_search \
  -H "Content-Type: application/json" \
  -d '{
    "size": 0,
    "query": {"range": {"@timestamp": {"gte": "now-1h"}}},
    "aggs": {
      "severity": {
        "terms": {"field": "log.level.keyword"}
      }
    }
  }' | jq .

# Error rate over time
curl -X POST http://localhost:9200/filebeat-*/_search \
  -H "Content-Type: application/json" \
  -d '{
    "size": 0,
    "query": {"match": {"log.level": "ERROR"}},
    "aggs": {
      "errors_over_time": {
        "date_histogram": {
          "field": "@timestamp",
          "fixed_interval": "5m"
        }
      }
    }
  }' | jq '.aggregations.errors_over_time.buckets[] | {time: .key_as_string, count: .doc_count}'
```

#### 4. Filebeat Status
```bash
# Check Filebeat container
docker compose ps filebeat

# View Filebeat logs
docker compose logs filebeat --tail 100

# Check Filebeat registry (tracks file positions)
docker compose exec filebeat filebeat export config

# Verify log shipping
docker compose exec filebeat filebeat test output
```

#### 5. OpenSearch Dashboards (Optional)
```bash
# If OpenSearch Dashboards is enabled
open http://localhost:5601

# Create index pattern:
# - Index pattern: filebeat-*
# - Time field: @timestamp

# Use Discover to explore logs
# Use Dashboard to create visualizations
```

---

## Monitoring Workflows

### Data Drift Detection

Continuous monitoring of data distribution changes.

#### Workflow
```
Predictions → Feature Extraction → Compare to Baseline → Calculate Drift Scores
                                         ↓
                                  Statistical Tests (KS, Chi-square, PSI)
                                         ↓
                                  EvidentlyAI Analysis
                                         ↓
                                  Update Prometheus Metrics
                                         ↓
                                  Evaluate Thresholds
                                         ↓
                            Trigger Alerts (if drift > threshold)
                                         ↓
                            Alertmanager → Notifications → Retraining
```

#### 1. Monitor Drift Continuously
```bash
# Check drift metrics
watch -n 30 'curl -s http://localhost:9090/api/v1/query?query=model_drift_score | jq ".data.result[] | {model: .metric.model_name, drift: .value[1]}"'

# Check EvidentlyAI drift
watch -n 30 'curl -s http://localhost:8086/api/v1/drift-scores | jq .'

# View drift in Grafana
open http://localhost:3000/d/evidentlyai-drift
```

#### 2. Baseline Management
```bash
# Check current baseline
curl http://localhost:8086/api/v1/baseline | jq .

# Update baseline (after retraining)
curl -X POST http://localhost:8086/api/v1/baseline \
  -H "Content-Type: application/json" \
  -d '{
    "dataset": "training_data_2025-01-15",
    "features": ["age", "systolic_bp", "heart_rate", ...],
    "description": "Post-retraining baseline"
  }'

# View baseline history
curl http://localhost:8086/api/v1/baseline/history | jq .
```

#### 3. Feature-Level Drift
```bash
# Check drift per feature
curl http://localhost:8086/metrics | grep evidently_feature_drift

# Query specific feature drift
curl -g 'http://localhost:9090/api/v1/query?query=evidently_feature_drift{feature="systolic_bp"}' | jq .

# Get top drifted features
curl http://localhost:8086/api/v1/drift-scores | jq '.feature_drifts | to_entries | sort_by(.value.psi) | reverse | .[0:5]'
```

---

### Model Performance Monitoring

Track model accuracy, precision, recall, and other metrics over time.

#### 1. Real-Time Metrics
```bash
# Prediction throughput
curl -g 'http://localhost:9090/api/v1/query?query=rate(model_predictions_total[5m])' | jq .

# Error rate
curl -g 'http://localhost:9090/api/v1/query?query=rate(model_predictions_total{status="error"}[5m])/rate(model_predictions_total[5m])' | jq .

# Latency percentiles
curl -g 'http://localhost:9090/api/v1/query?query=histogram_quantile(0.50, rate(model_inference_duration_seconds_bucket[5m]))' | jq .
curl -g 'http://localhost:9090/api/v1/query?query=histogram_quantile(0.95, rate(model_inference_duration_seconds_bucket[5m]))' | jq .
curl -g 'http://localhost:9090/api/v1/query?query=histogram_quantile(0.99, rate(model_inference_duration_seconds_bucket[5m]))' | jq .
```

#### 2. Model Accuracy Tracking
```bash
# Check model accuracy over time (requires ground truth labels)
# This is typically done via batch evaluation

# Trigger evaluation
curl -X POST http://localhost:8087/api/v1/evaluate-model \
  -H "Content-Type: application/json" \
  -d '{
    "model_name": "clinical-risk-model",
    "evaluation_data": "s3://clinical-data-gold/evaluation/2025-01-15/"
  }' | jq .

# View evaluation results
curl http://localhost:8087/api/v1/evaluation-results/clinical-risk-model | jq .

# Check metrics in MLflow
curl http://localhost:5050/api/v1/mlflow/runs/search \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"filter": "tags.evaluation = \"true\""}' | \
  jq '.runs[] | {run_id, metrics: .data.metrics}'
```

#### 3. Prediction Distribution
```bash
# Check prediction score distribution
curl -X POST http://localhost:9200/predictions-*/_search \
  -H "Content-Type: application/json" \
  -d '{
    "size": 0,
    "aggs": {
      "prediction_histogram": {
        "histogram": {
          "field": "prediction_score",
          "interval": 0.1
        }
      }
    }
  }' | jq '.aggregations.prediction_histogram.buckets[] | {range: .key, count: .doc_count}'
```

---

### Data Quality Monitoring

Ensure data integrity and completeness.

#### 1. Schema Validation
```bash
# Check schema consistency
curl http://localhost:8087/api/v1/schema-validation \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{
    "layer": "silver",
    "date": "2025-01-15"
  }' | jq .

# Expected response:
# {
#   "schema_valid": true,
#   "column_count": 45,
#   "missing_columns": [],
#   "unexpected_columns": [],
#   "type_mismatches": []
# }
```

#### 2. Completeness Checks
```bash
# Check for missing values
curl http://localhost:8087/api/v1/completeness \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{
    "layer": "gold",
    "date": "2025-01-15"
  }' | jq .

# Expected response:
# {
#   "completeness_score": 0.98,
#   "missing_percentages": {
#     "age": 0.0,
#     "systolic_bp": 0.02,
#     "cholesterol": 0.05
#   }
# }

# View in Grafana
open http://localhost:3000/d/data-quality?var-layer=gold
```

#### 3. Freshness Monitoring
```bash
# Check feature freshness
curl -g 'http://localhost:9090/api/v1/query?query=feature_freshness_seconds' | jq '.data.result[] | {feature_store: .metric.store, freshness_seconds: .value[1]}'

# Expected: < 21600 (6 hours)

# Check last sync time
docker compose exec redis redis-cli GET "feature_sync:last_update"

# Alert if stale
FRESHNESS=$(curl -s 'http://localhost:9090/api/v1/query?query=feature_freshness_seconds' | jq -r '.data.result[0].value[1]')
if [ "$FRESHNESS" -gt 21600 ]; then
  echo "WARNING: Features are stale (${FRESHNESS}s old)"
fi
```

#### 4. Outlier Detection
```bash
# Run outlier detection
curl -X POST http://localhost:8087/api/v1/outlier-detection \
  -H "Content-Type: application/json" \
  -d '{
    "dataset": "current_predictions",
    "features": ["age", "systolic_bp", "heart_rate"],
    "method": "isolation_forest"
  }' | jq .

# Expected response:
# {
#   "outliers_detected": 12,
#   "outlier_percentage": 0.02,
#   "outlier_features": {
#     "age": 2,
#     "systolic_bp": 8,
#     "heart_rate": 2
#   }
# }
```

---

### System Health Monitoring

Monitor infrastructure and service health.

#### 1. Service Uptime
```bash
# Check all services up
curl 'http://localhost:9090/api/v1/query?query=up' | jq '.data.result[] | {job: .metric.job, instance: .metric.instance, up: .value[1]}'

# Services that are down
curl 'http://localhost:9090/api/v1/query?query=up == 0' | jq .
```

#### 2. Resource Usage
```bash
# CPU usage by container
curl -g 'http://localhost:9090/api/v1/query?query=rate(container_cpu_usage_seconds_total[5m])' | jq '.data.result[] | {container: .metric.container_label_com_docker_compose_service, cpu_usage: .value[1]}'

# Memory usage by container
curl -g 'http://localhost:9090/api/v1/query?query=container_memory_usage_bytes' | jq '.data.result[] | {container: .metric.container_label_com_docker_compose_service, memory_mb: (.value[1] | tonumber / 1048576)}'

# Disk I/O
curl -g 'http://localhost:9090/api/v1/query?query=rate(container_fs_reads_bytes_total[5m])' | jq .
```

#### 3. Network Metrics
```bash
# Network traffic
curl -g 'http://localhost:9090/api/v1/query?query=rate(container_network_receive_bytes_total[5m])' | jq '.data.result[] | {container: .metric.name, rx_bytes_per_sec: .value[1]}'

curl -g 'http://localhost:9090/api/v1/query?query=rate(container_network_transmit_bytes_total[5m])' | jq '.data.result[] | {container: .metric.name, tx_bytes_per_sec: .value[1]}'
```

---

## Alert Configuration

### Alert Rules

View configured alert rules:

```bash
# List all alert rules
curl http://localhost:9090/api/v1/rules | jq '.data.groups[] | {name: .name, rules: [.rules[] | {alert: .name, severity: .labels.severity}]}'

# Check firing alerts
curl http://localhost:9090/api/v1/alerts | jq '.data.alerts[] | select(.state == "firing") | {alertname: .labels.alertname, severity: .labels.severity}'
```

### Key Alert Rules

**Data Drift Alerts**:
```yaml
- alert: ModelDriftDetected
  expr: model_drift_score > 0.1
  for: 30m
  labels:
    severity: warning
  annotations:
    summary: "Model drift detected"
    description: "Drift score {{ $value }} exceeds threshold 0.1"

- alert: CriticalModelDrift
  expr: model_drift_score > 0.3
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "Critical model drift detected"
    description: "Drift score {{ $value }} exceeds critical threshold 0.3"
```

**Performance Alerts**:
```yaml
- alert: ModelLatencyHigh
  expr: histogram_quantile(0.95, rate(model_inference_duration_seconds_bucket[5m])) > 0.5
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Model inference latency high"
    description: "P95 latency {{ $value }}s exceeds 500ms"

- alert: ModelErrorRateHigh
  expr: rate(model_predictions_total{status="error"}[5m]) / rate(model_predictions_total[5m]) > 0.05
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "High model error rate"
    description: "Error rate {{ $value | humanizePercentage }} exceeds 5%"
```

**Data Quality Alerts**:
```yaml
- alert: FeatureFreshnessLow
  expr: feature_freshness_seconds > 21600  # 6 hours
  for: 30m
  labels:
    severity: warning
  annotations:
    summary: "Feature store is stale"
    description: "Features not updated for {{ $value | humanizeDuration }}"

- alert: DataQualityLow
  expr: data_quality_score < 0.8
  for: 15m
  labels:
    severity: warning
  annotations:
    summary: "Data quality degraded"
    description: "Quality score {{ $value }} below threshold 0.8"
```

### Test Alert Firing

```bash
# Simulate high latency
# Generate many slow predictions
for i in {1..100}; do
  curl -X POST http://localhost:8000/v1/predict \
    -H "Content-Type: application/json" \
    -d '{"model_name": "clinical-risk-model", "patient_id": "TEST_'$i'"}' &
done
wait

# Wait for alert to fire (10 minutes for threshold)
sleep 600

# Check if alert is firing
curl http://localhost:9090/api/v1/alerts | jq '.data.alerts[] | select(.labels.alertname == "ModelLatencyHigh")'

# Check in Alertmanager
curl http://localhost:9093/api/v2/alerts | jq '.[] | select(.labels.alertname == "ModelLatencyHigh")'
```

---

## Dashboards

### Available Dashboards

1. **Clinical MLOps Overview**
   - System-wide health
   - Key metrics summary
   - Active alerts
   - Service status

2. **Clinical Data Pipeline**
   - Data flow Bronze → Silver → Gold
   - Processing rates
   - Data quality scores

3. **Data Quality Monitoring**
   - Schema validation
   - Completeness checks
   - Outlier detection
   - Freshness monitoring

4. **Model Performance**
   - Prediction throughput
   - Latency percentiles
   - Error rates
   - Cache performance

5. **EvidentlyAI Drift Monitoring**
   - Data drift scores
   - Model drift scores
   - Feature-level drift
   - Drift trends

6. **Prediction Service**
   - Request rates
   - Response times
   - Cache hit rates
   - Error distribution

7. **ML Pipeline Health**
   - Training job status
   - MLflow experiments
   - Model registry
   - Deployment status

### Dashboard Screenshots & URLs

```bash
# 1. Clinical MLOps Overview
open http://localhost:3000/d/clinical-mlops-overview

# 2. Model Performance
open http://localhost:3000/d/model-performance

# 3. EvidentlyAI Drift
open http://localhost:3000/d/evidentlyai-drift

# 4. Data Quality
open http://localhost:3000/d/data-quality

# 5. Prediction Service
open http://localhost:3000/d/prediction-service
```

---

## Resource Limits Verification

### Docker Compose Limits

```bash
# Prometheus
docker inspect prometheus | jq '.[0].HostConfig.Memory, .[0].HostConfig.NanoCpus, .[0].HostConfig.Tmpfs'
# Expected:
# Memory: 536870912 (512Mi)
# NanoCpus: 500000000 (0.5 CPU)
# Tmpfs: {"/tmp": "size=512m"}

# Grafana
docker inspect grafana | jq '.[0].HostConfig.Memory, .[0].HostConfig.NanoCpus'
# Expected:
# Memory: 536870912 (512Mi)
# NanoCpus: 500000000 (0.5 CPU)

# Alertmanager
docker inspect alertmanager | jq '.[0].HostConfig.Memory, .[0].HostConfig.NanoCpus'
# Expected:
# Memory: 268435456 (256Mi)
# NanoCpus: 300000000 (0.3 CPU)
```

### Kubernetes Limits

```bash
# Prometheus
kubectl get pod -n clinical-mlops -l app=prometheus -o jsonpath='{.items[0].spec.containers[0].resources}' | jq .
# Expected:
# {
#   "limits": {"cpu": "500m", "memory": "512Mi", "ephemeral-storage": "1Gi"},
#   "requests": {"cpu": "200m", "memory": "256Mi", "ephemeral-storage": "500Mi"}
# }

# Grafana
kubectl get pod -n clinical-mlops -l app=grafana -o jsonpath='{.items[0].spec.containers[0].resources}' | jq .

# Alertmanager
kubectl get pod -n clinical-mlops -l app=alertmanager -o jsonpath='{.items[0].spec.containers[0].resources}' | jq .
```

### Storage Monitoring

```bash
# Check Prometheus storage
docker exec prometheus df -h /prometheus
# Expected: < 5GB used

# Check Grafana storage
docker exec grafana df -h /var/lib/grafana

# Check OpenSearch storage
curl http://localhost:9200/_cat/indices?v | awk '{sum+=$9} END {print "Total:", sum/1024/1024/1024, "GB"}'
```

---

## Troubleshooting

### Issue 1: Prometheus Not Scraping Targets

**Symptoms**:
- Targets show "down" in Prometheus UI
- No metrics available
- "Context deadline exceeded" errors

**Diagnosis**:
```bash
curl http://localhost:9090/api/v1/targets | jq '.data.activeTargets[] | select(.health != "up")'
docker compose logs prometheus --tail 100 | grep -i error
```

**Solutions**:
```bash
# Solution 1: Check target service is running
docker compose ps model-serving
docker compose restart model-serving

# Solution 2: Verify metrics endpoint
curl http://localhost:8000/metrics

# Solution 3: Check network connectivity
docker compose exec prometheus ping model-serving

# Solution 4: Reload Prometheus config
curl -X POST http://localhost:9090/-/reload
```

### Issue 2: Grafana Dashboards Not Loading

**Symptoms**:
- Blank dashboards
- "No data" in panels
- Datasource errors

**Diagnosis**:
```bash
curl -u admin:admin http://localhost:3000/api/datasources | jq .
curl -u admin:admin -X POST http://localhost:3000/api/datasources/proxy/1/api/v1/query?query=up
docker compose logs grafana --tail 100
```

**Solutions**:
```bash
# Solution 1: Test Prometheus datasource
curl -u admin:admin -X POST http://localhost:3000/api/datasources/proxy/1/api/v1/query?query=up

# Solution 2: Recreate datasource
curl -u admin:admin -X DELETE http://localhost:3000/api/datasources/1
curl -u admin:admin -X POST http://localhost:3000/api/datasources \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Prometheus",
    "type": "prometheus",
    "url": "http://prometheus:9090",
    "access": "proxy",
    "isDefault": true
  }'

# Solution 3: Restart Grafana
docker compose restart grafana
```

### Issue 3: Alerts Not Firing

**Symptoms**:
- Expected alerts not appearing
- No notifications received
- Alert rules inactive

**Diagnosis**:
```bash
curl http://localhost:9090/api/v1/rules | jq '.data.groups[].rules[] | select(.type == "alerting") | {name: .name, state: .state}'
curl http://localhost:9090/api/v1/alerts | jq .
docker compose logs prometheus | grep -i alert
```

**Solutions**:
```bash
# Solution 1: Check alert rule syntax
curl http://localhost:9090/api/v1/rules | jq '.data.groups[].rules[] | select(.type == "alerting") | select(.health != "ok")'

# Solution 2: Verify metrics exist
curl 'http://localhost:9090/api/v1/query?query=model_drift_score'

# Solution 3: Check evaluation interval
docker compose exec prometheus cat /etc/prometheus/prometheus.yml | grep evaluation_interval

# Solution 4: Reload rules
curl -X POST http://localhost:9090/-/reload

# Solution 5: Lower threshold for testing
# Edit alert rule temporarily to fire immediately
```

### Issue 4: EvidentlyAI Service Not Working

**Symptoms**:
- 500 errors from drift detection
- No metrics exposed
- Service crashes

**Diagnosis**:
```bash
docker compose ps evidentlyai-service
docker compose logs evidentlyai-service --tail 200
curl http://localhost:8086/health
```

**Solutions**:
```bash
# Solution 1: Check service logs
docker compose logs evidentlyai-service --tail 200

# Solution 2: Verify baseline data exists
curl http://localhost:8086/api/v1/baseline

# Solution 3: Restart service
docker compose restart evidentlyai-service

# Solution 4: Check dependencies (Redis, MinIO)
docker compose ps redis minio

# Solution 5: Reinitialize baseline
curl -X POST http://localhost:8086/api/v1/baseline \
  -H "Content-Type: application/json" \
  -d '{"dataset": "training_data", "features": [...]}'
```

### Issue 5: High Prometheus Storage Usage

**Symptoms**:
- Prometheus volume > 10GB
- Slow queries
- "out of disk" errors

**Diagnosis**:
```bash
docker exec prometheus df -h /prometheus
curl http://localhost:9090/api/v1/status/tsdb | jq .
```

**Solutions**:
```bash
# Solution 1: Check retention settings
docker compose exec prometheus cat /etc/prometheus/prometheus.yml | grep retention

# Solution 2: Reduce retention (edit docker-compose.yml)
# --storage.tsdb.retention.time=15d (default: 15d)
# --storage.tsdb.retention.size=10GB

# Solution 3: Compact TSDB
curl -X POST http://localhost:9090/api/v1/admin/tsdb/clean_tombstones

# Solution 4: Delete old data
curl -X POST 'http://localhost:9090/api/v1/admin/tsdb/delete_series?match[]={__name__=~".+"}&start=0&end='$(date -d '30 days ago' +%s)

# Solution 5: Restart Prometheus to apply retention
docker compose restart prometheus
```

### Issue 6: OpenSearch Out of Memory

**Symptoms**:
- OpenSearch service crashes
- "circuit breaker" errors
- Slow log queries

**Diagnosis**:
```bash
docker stats opensearch --no-stream
curl http://localhost:9200/_cluster/health
curl http://localhost:9200/_nodes/stats | jq '.nodes[].jvm.mem'
```

**Solutions**:
```bash
# Solution 1: Increase memory limit (docker-compose.yml)
# Change limits: memory: 2Gi

# Solution 2: Reduce index replicas
curl -X PUT http://localhost:9200/filebeat-*/_settings \
  -H "Content-Type: application/json" \
  -d '{"index": {"number_of_replicas": 0}}'

# Solution 3: Delete old indices
curl -X DELETE http://localhost:9200/filebeat-$(date -d '30 days ago' +%Y.%m.%d)

# Solution 4: Clear cache
curl -X POST http://localhost:9200/_cache/clear

# Solution 5: Restart OpenSearch
docker compose restart opensearch
```

---

## Quick Reference

### Service URLs
```
Prometheus:     http://localhost:9090
Grafana:        http://localhost:3000 (admin/admin)
Alertmanager:   http://localhost:9093
EvidentlyAI:    http://localhost:8086
Monitoring:     http://localhost:8087
OpenSearch:     http://localhost:9200
```

### Key Commands
```bash
# Start Level 6
./pipeline-manager.sh --start --level 6

# Check metrics
curl http://localhost:9090/api/v1/query?query=up

# View dashboards
open http://localhost:3000

# Check alerts
curl http://localhost:9093/api/v2/alerts

# Test drift detection
curl -X POST http://localhost:8086/api/v1/test-drift -d '{"test_type": "data_drift", "synthetic_drift": true}'

# Search logs
curl -X POST http://localhost:9200/filebeat-*/_search -d '{"query": {"match_all": {}}, "size": 10}'

# Monitor resources
docker stats prometheus grafana alertmanager monitoring-service --no-stream
```

### Key Metrics Queries
```promql
# Prediction rate
rate(model_predictions_total[5m])

# Latency p95
histogram_quantile(0.95, rate(model_inference_duration_seconds_bucket[5m]))

# Error rate
rate(model_predictions_total{status="error"}[5m]) / rate(model_predictions_total[5m])

# Cache hit rate
redis_cache_hit_rate

# Drift score
model_drift_score

# Data quality
data_quality_score

# Feature freshness
feature_freshness_seconds
```

### Alert Thresholds
```
ModelDriftDetected:        drift > 0.1 for 30m
CriticalModelDrift:        drift > 0.3 for 5m
ModelLatencyHigh:          p95 > 500ms for 10m
ModelErrorRateHigh:        error_rate > 5% for 5m
FeatureFreshnessLow:       freshness > 6h for 30m
DataQualityLow:            quality < 0.8 for 15m
```

---

## Next Steps

1. **Production Deployment**:
   - Deploy observability stack to Kubernetes
   - Configure persistent storage for Prometheus
   - Set up external Alertmanager receivers (Slack, PagerDuty)
   - Enable OpenSearch authentication
   - Configure log retention policies

2. **Advanced Monitoring**:
   - Distributed tracing with Jaeger
   - Custom business metrics
   - SLO/SLI tracking
   - Cost monitoring
   - Multi-region monitoring

3. **Integration**:
   - Connect EvidentlyAI to retraining DAG
   - Automated rollback on performance degradation
   - Incident management integration
   - On-call rotation setup

---

**Last Updated**: 2025-01-15
**Version**: 1.0.0
**Maintainer**: MLOps Platform Team
