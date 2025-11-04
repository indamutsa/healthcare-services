# SLO Monitoring Runbook

## Overview
This runbook covers the operational procedures for managing Service Level Objectives (SLOs) across the Clinical MLOps platform. It includes monitoring, alerting, and response procedures for SLO violations.

## SLO Definitions

### Platform SLOs
- **Availability**: 99.9% (43m 12s error budget per month)
- **Latency**: 95th percentile < 1s
- **Throughput**: 1000 req/min per service

### Critical Service SLOs
- **Clinical Gateway**: 99.9% availability, 500ms latency
- **Model Serving**: 99.5% availability, 2s latency
- **Data Pipeline**: 99.5% availability, 5min processing lag

### ML Model SLOs
- **Clinical Risk Model**: 80% accuracy, 75% precision/recall
- **Adverse Event Predictor**: 75% accuracy, 70% precision, 80% recall

## Monitoring Dashboard

### SLO Dashboard Access
- **URL**: `http://grafana:3000/d/slo-dashboard`
- **Refresh Interval**: 30 seconds
- **Default Time Range**: 7 days

### Key Dashboard Panels
1. **Platform Overview**: Overall SLO compliance status
2. **Service Health**: Individual service SLO metrics
3. **Error Budget**: Remaining error budget and burn rate
4. **ML Model Performance**: Model accuracy and drift metrics
5. **Infrastructure**: Resource utilization and capacity

## Alerting and Escalation

### SLO Alert Types

#### Critical Alerts (Immediate Response)
- `SLOAvailabilityViolation`: Error rate > 0.1% for 5 minutes
- `PlatformWideSLOViolation`: Platform error rate > 1%
- `CriticalServiceSLOViolation`: Critical service error rate > 0.5%

#### Warning Alerts (Investigation Required)
- `SLOLatencyViolation`: 95th percentile latency > 1s
- `SLOModelPerformanceViolation`: Model accuracy < 75%
- `SLODataPipelineViolation`: Data pipeline lag > 5 minutes

#### Error Budget Alerts
- `SLOErrorBudgetBurnRate`: Burn rate 5x higher than average
- `SLOErrorBudgetExhausted`: Monthly error budget exhausted

### Escalation Policy

#### Level 1 (Platform Team)
- **Timeout**: 5 minutes
- **Channels**: Slack platform alerts
- **Actions**: Initial investigation and triage

#### Level 2 (DevOps Team)
- **Timeout**: 15 minutes
- **Channels**: Slack devops alerts, PagerDuty
- **Actions**: Deep investigation and remediation

#### Level 3 (Management)
- **Timeout**: 30 minutes
- **Channels**: Slack management, PagerDuty critical
- **Actions**: Business impact assessment and communication

## Response Procedures

### SLO Violation Response

#### Step 1: Initial Assessment
1. **Check Dashboard**: Verify SLO violation on Grafana dashboard
2. **Review Alerts**: Check Prometheus alerts for details
3. **Identify Scope**: Determine if violation is isolated or platform-wide

#### Step 2: Immediate Actions
1. **Isolate Impact**: Determine affected services and users
2. **Communicate Status**: Update status page and notify stakeholders
3. **Gather Metrics**: Collect relevant logs and metrics

#### Step 3: Root Cause Analysis
1. **Check Service Health**: Verify service availability and performance
2. **Review Recent Changes**: Check deployment logs and configuration changes
3. **Analyze Metrics**: Examine error rates, latency, and resource utilization

#### Step 4: Remediation
1. **Implement Fix**: Apply configuration changes or code fixes
2. **Monitor Recovery**: Watch for SLO compliance restoration
3. **Validate Resolution**: Confirm SLO metrics return to normal

### Error Budget Management

#### Burn Rate Analysis
- **Fast Burn (>5x)**: Immediate action required
- **Slow Burn (>1.5x)**: Investigation and planning required
- **Normal Burn**: Monitor and maintain

#### Error Budget Recovery
1. **Calculate Remaining Budget**: Determine available error time
2. **Prioritize Fixes**: Focus on high-impact issues
3. **Implement Controls**: Add monitoring and alerting for prevention

## Operational Commands

### Prometheus Queries

#### Check Current SLO Compliance
```promql
# Availability SLO
100 * (1 - (sum(rate(http_server_requests_total{status=~"5.."}[1h])) / sum(rate(http_server_requests_total[1h]))))

# Latency SLO
histogram_quantile(0.95, rate(http_server_request_duration_seconds_bucket[5m]))

# Error Budget
100 - (sum(rate(http_server_requests_total{status=~"5.."}[7d])) / sum(rate(http_server_requests_total[7d])) * 100)
```

#### Service-Specific SLO Checks
```bash
# Check clinical gateway SLO
curl -s "http://prometheus:9090/api/v1/query?query=100 * (1 - (sum(rate(http_server_requests_total{service=\"clinical-gateway\",status=~\"5..\"}[1h])) / sum(rate(http_server_requests_total{service=\"clinical-gateway\"}[1h]))))"

# Check model serving latency
curl -s "http://prometheus:9090/api/v1/query?query=histogram_quantile(0.95, rate(model_inference_duration_seconds_bucket{service=\"model-serving\"}[5m]))"
```

### Grafana Dashboard Operations

#### Export Dashboard Configuration
```bash
# Export SLO dashboard
curl -s -H "Authorization: Bearer $GRAFANA_TOKEN" "http://grafana:3000/api/dashboards/uid/slo-dashboard" | jq .
```

#### Update Dashboard Variables
```bash
# Update time range
curl -X PUT -H "Authorization: Bearer $GRAFANA_TOKEN" -H "Content-Type: application/json" "http://grafana:3000/api/dashboards/uid/slo-dashboard" -d @updated-dashboard.json
```

## Maintenance Procedures

### SLO Configuration Updates

#### Add New Service SLO
1. Update `monitoring/slo-config.yaml`
2. Add Prometheus recording rules
3. Update Grafana dashboard
4. Test alerting rules

#### Modify SLO Targets
1. Update configuration files
2. Communicate changes to stakeholders
3. Update documentation
4. Monitor impact on error budgets

### Alert Rule Management

#### Create New Alert Rule
```yaml
# Add to monitoring/prometheus/alerts/slo-alerts.yaml
- alert: NewSLOViolation
  expr: your_slo_metric > threshold
  for: 5m
  labels:
    severity: warning
    team: platform
    slo: new-slo
  annotations:
    summary: "New SLO violation detected"
    description: "SLO metric {{ $labels.metric }} is above threshold"
```

#### Test Alert Rules
```bash
# Check rule syntax
promtool check rules monitoring/prometheus/alerts/slo-alerts.yaml

# Test alert expression
curl -s "http://prometheus:9090/api/v1/query?query=your_slo_metric"
```

## Troubleshooting

### Common Issues

#### SLO Dashboard Not Loading
1. Check Grafana service status
2. Verify Prometheus data source
3. Check dashboard JSON syntax
4. Validate metric availability

#### Alerts Not Firing
1. Check Prometheus rule evaluation
2. Verify alert expression syntax
3. Check Alertmanager configuration
4. Validate notification channels

#### Metrics Missing
1. Check service instrumentation
2. Verify Prometheus scrape configuration
3. Check network connectivity
4. Validate metric naming conventions

### Performance Optimization

#### Query Optimization
- Use recording rules for complex queries
- Optimize time ranges for SLO calculations
- Implement query caching where appropriate

#### Storage Optimization
- Configure retention policies
- Implement downsampling for historical data
- Use remote storage for long-term retention

## Best Practices

1. **Set Realistic SLOs**: Base targets on historical performance
2. **Monitor Error Budgets**: Track consumption and plan accordingly
3. **Automate Responses**: Use automated remediation where possible
4. **Regular Reviews**: Conduct monthly SLO reviews with stakeholders
5. **Document Incidents**: Maintain runbooks for common SLO violations
6. **Continuous Improvement**: Use SLO data to drive platform improvements

## References
- [SRE Book: Implementing SLOs](https://sre.google/sre-book/service-level-objectives/)
- [Prometheus Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Grafana Dashboard Documentation](https://grafana.com/docs/grafana/latest/dashboards/)