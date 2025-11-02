# Level 7 Platform Monitoring and Alerting Setup

## Overview

This document provides comprehensive monitoring and alerting configuration for Level 7 Platform Engineering components. It includes Prometheus metrics collection, Grafana dashboards, Alertmanager rules, and observability best practices for KServe, Knative Serving, Argo Rollouts, and Istio integration.

## Monitoring Architecture

### 📊 Monitoring Stack Components

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Applications   │───▶│   Prometheus    │───▶│   Grafana       │
│   (KServe)      │    │   (Metrics)     │    │   (Dashboards)  │
│   (Knative)     │    │                 │    │                 │
│   (Argo)        │    ┌─────────────────┐    ┌─────────────────┐
│   (Istio)       │───▶│   Alertmanager  │    │   PagerDuty     │
└─────────────────┘    │   (Alerts)      │───▶│   (On-call)     │
                       └─────────────────┘    └─────────────────┘
```

## Prometheus Configuration

### Core Prometheus Setup

```yaml
# prometheus-config.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prometheus-server-conf
  namespace: monitoring
  labels:
    name: prometheus-server-conf
data:
  prometheus.yml: |
    global:
      scrape_interval: 15s
      evaluation_interval: 15s
      external_labels:
        cluster: 'clinical-trials'
        environment: 'production'

    rule_files:
      - "/etc/prometheus/rules/*.yml"
      - "/etc/prometheus/rules/*.yaml"

    alerting:
      alertmanagers:
        - static_configs:
            - targets:
              - alertmanager:9093

    scrape_configs:
      # KServe Metrics
      - job_name: 'kserve-controller'
        static_configs:
          - targets: ['kserve-controller.kserve-system.svc.cluster.local:9090']
        metrics_path: /metrics
        scrape_interval: 30s
        scrape_timeout: 10s

      - job_name: 'kserve-webhook'
        static_configs:
          - targets: ['kserve-webhook-server-service.kserve-system.svc.cluster.local:9443']
        metrics_path: /metrics
        scheme: https
        tls_config:
          insecure_skip_verify: true
        scrape_interval: 30s

      # Knative Serving Metrics
      - job_name: 'knative-controller'
        static_configs:
          - targets: ['knative-controller.knative-serving.svc.cluster.local:9090']
        metrics_path: /metrics
        scrape_interval: 30s

      - job_name: 'knative-activator'
        static_configs:
          - targets: ['knative-activator.knative-serving.svc.cluster.local:8012']
        metrics_path: /metrics
        scrape_interval: 15s

      - job_name: 'knative-autoscaler'
        static_configs:
          - targets: ['knative-autoscaler.knative-serving.svc.cluster.local:8080']
        metrics_path: /metrics
        scrape_interval: 30s

      # Argo Rollouts Metrics
      - job_name: 'argo-rollouts'
        static_configs:
          - targets: ['argo-rollouts-metrics.argocd.svc.cluster.local:8090']
        metrics_path: /metrics
        scrape_interval: 30s

      # Istio Metrics
      - job_name: 'istio-pilot'
        static_configs:
          - targets: ['istiod.istio-system.svc.cluster.local:15014']
        metrics_path: /metrics
        scrape_interval: 30s

      - job_name: 'istio-mesh'
        kubernetes_sd_configs:
          - role: endpoints
            namespaces:
              names:
                - istio-system
                - kserve-system
                - knative-serving
        relabel_configs:
          - source_labels: [__meta_kubernetes_service_name, __meta_kubernetes_endpoint_port_name]
            action: keep
            regex: (istio-proxy|http);.*
          - source_labels: [__meta_kubernetes_namespace]
            action: replace
            target_label: namespace
          - source_labels: [__meta_kubernetes_service_name]
            action: replace
            target_label: service
          - source_labels: [__meta_kubernetes_pod_name]
            action: replace
            target_label: pod

      # Model Services Metrics
      - job_name: 'model-services'
        kubernetes_sd_configs:
          - role: endpoints
            namespaces:
              names:
                - kserve-system
        relabel_configs:
          - source_labels: [__meta_kubernetes_service_name]
            regex: model-serving.*
            action: keep
          - source_labels: [__meta_kubernetes_endpoint_port_name]
            regex: http
            action: keep
          - source_labels: [__meta_kubernetes_namespace]
            action: replace
            target_label: namespace
          - source_labels: [__meta_kubernetes_service_name]
            action: replace
            target_label: service
          - source_labels: [__meta_kubernetes_pod_name]
            action: replace
            target_label: pod

      # Kubernetes API Server
      - job_name: 'kubernetes-apiservers'
        kubernetes_sd_configs:
          - role: endpoints
        scheme: https
        tls_config:
          ca_file: /var/run/secrets/kubernetes.io/serviceaccount/ca.crt
        bearer_token_file: /var/run/secrets/kubernetes.io/serviceaccount/token
        relabel_configs:
          - source_labels: [__meta_kubernetes_namespace, __meta_kubernetes_service_name, __meta_kubernetes_endpoint_port_name]
            action: keep
            regex: default;kubernetes;https

      # Node Exporter
      - job_name: 'kubernetes-nodes'
        kubernetes_sd_configs:
          - role: node
        relabel_configs:
          - action: labelmap
            regex: __meta_kubernetes_node_label_(.+)

    remote_write:
      - url: "http://thanos-receive.monitoring.svc.cluster.local:19291/api/v1/receive"
        queue_config:
          max_samples_per_send: 1000
          max_shards: 200
          capacity: 2500
```

### Service Monitor Configurations

```yaml
# kserve-servicemonitor.yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: kserve-controller-metrics
  namespace: kserve-system
  labels:
    app.kubernetes.io/name: kserve
    app.kubernetes.io/component: controller
spec:
  selector:
    matchLabels:
      app: kserve-controller
  namespaceSelector:
    matchNames:
      - kserve-system
  endpoints:
  - port: metrics
    interval: 30s
    path: /metrics
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: kserve-webhook-metrics
  namespace: kserve-system
  labels:
    app.kubernetes.io/name: kserve
    app.kubernetes.io/component: webhook
spec:
  selector:
    matchLabels:
      app: kserve-webhook-server
  namespaceSelector:
    matchNames:
      - kserve-system
  endpoints:
  - port: metrics
    interval: 30s
    path: /metrics
---
# knative-servicemonitor.yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: knative-controller-metrics
  namespace: knative-serving
  labels:
    app.kubernetes.io/name: knative-serving
    app.kubernetes.io/component: controller
spec:
  selector:
    matchLabels:
      app: knative-controller
  namespaceSelector:
    matchNames:
      - knative-serving
  endpoints:
  - port: metrics
    interval: 30s
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: knative-activator-metrics
  namespace: knative-serving
  labels:
    app.kubernetes.io/name: knative-serving
    app.kubernetes.io/component: activator
spec:
  selector:
    matchLabels:
      app: knative-activator
  namespaceSelector:
    matchNames:
      - knative-serving
  endpoints:
  - port: metrics
    interval: 15s
---
# argo-rollouts-servicemonitor.yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: argo-rollouts-metrics
  namespace: argocd
  labels:
    app.kubernetes.io/name: argo-rollouts
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: argo-rollouts
  namespaceSelector:
    matchNames:
      - argocd
  endpoints:
  - port: metrics
    interval: 30s
```

## Alertmanager Configuration

### Alertmanager Setup

```yaml
# alertmanager-config.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: alertmanager-config
  namespace: monitoring
  labels:
    name: alertmanager-config
data:
  alertmanager.yml: |
    global:
      smtp_smarthost: 'smtp.company.com:587'
      smtp_from: 'alerts@clinical-trials.local'
      smtp_auth_username: 'alerts@clinical-trials.local'
      smtp_auth_password: 'your-smtp-password'
      
    route:
      group_by: ['alertname', 'cluster', 'service']
      group_wait: 10s
      group_interval: 10s
      repeat_interval: 1h
      receiver: 'web.hook'
      routes:
      - match:
          severity: critical
        receiver: 'critical-alerts'
        group_wait: 5s
        repeat_interval: 30m
      - match:
          severity: warning
        receiver: 'warning-alerts'
        group_wait: 10s
        repeat_interval: 2h
      - match:
          severity: info
        receiver: 'info-alerts'
        group_wait: 30s
        repeat_interval: 24h

    receivers:
    - name: 'web.hook'
      webhook_configs:
      - url: 'http://notification-service.monitoring.svc.cluster.local:8080/webhook'
        send_resolved: true
        http_config:
          basic_auth:
            username: 'prometheus'
            password: 'webhook-password'

    - name: 'critical-alerts'
      pagerduty_configs:
      - service_key: 'your-pagerduty-service-key'
        description: '{{ .CommonAnnotations.summary }}'
        details:
          cluster: '{{ .CommonLabels.cluster }}'
          service: '{{ .CommonLabels.service }}'
          severity: '{{ .CommonLabels.severity }}'
      email_configs:
      - to: 'oncall@clinical-trials.local'
        subject: '[CRITICAL] {{ .GroupLabels.alertname }} in {{ .GroupLabels.cluster }}'
        body: |
          {{ range .Alerts }}
          Alert: {{ .Annotations.summary }}
          Description: {{ .Annotations.description }}
          Severity: {{ .Labels.severity }}
          Service: {{ .Labels.service }}
          Namespace: {{ .Labels.namespace }}
          Time: {{ .StartsAt }}
          {{ end }}
      slack_configs:
      - api_url: 'https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK'
        channel: '#critical-alerts'
        title: 'Critical Alert: {{ .GroupLabels.alertname }}'
        text: '{{ range .Alerts }}{{ .Annotations.description }}{{ end }}'
        send_resolved: true

    - name: 'warning-alerts'
      email_configs:
      - to: 'devops-team@clinical-trials.local'
        subject: '[WARNING] {{ .GroupLabels.alertname }} in {{ .GroupLabels.cluster }}'
        body: |
          {{ range .Alerts }}
          Alert: {{ .Annotations.summary }}
          Description: {{ .Annotations.description }}
          Severity: {{ .Labels.severity }}
          Service: {{ .Labels.service }}
          Namespace: {{ .Labels.namespace }}
          Time: {{ .StartsAt }}
          {{ end }}
      slack_configs:
      - api_url: 'https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK'
        channel: '#warnings'
        title: 'Warning Alert: {{ .GroupLabels.alertname }}'
        text: '{{ range .Alerts }}{{ .Annotations.description }}{{ end }}'
        send_resolved: true

    - name: 'info-alerts'
      email_configs:
      - to: 'team@clinical-trials.local'
        subject: '[INFO] {{ .GroupLabels.alertname }} in {{ .GroupLabels.cluster }}'
        body: |
          {{ range .Alerts }}
          Alert: {{ .Annotations.summary }}
          Description: {{ .Annotations.description }}
          Service: {{ .Labels.service }}
          Namespace: {{ .Labels.namespace }}
          Time: {{ .StartsAt }}
          {{ end }}
```

## Alert Rules

### KServe Alert Rules

```yaml
# kserve-alerts.yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: kserve-alerts
  namespace: monitoring
  labels:
    prometheus: k8s
    role: alert-rules
spec:
  groups:
  - name: kserve.rules
    rules:
    - alert: KServeControllerDown
      expr: up{job="kserve-controller"} == 0
      for: 1m
      labels:
        severity: critical
        service: kserve-controller
        component: kserve
      annotations:
        summary: "KServe controller is down"
        description: "KServe controller has been down for more than 1 minute."
        runbook_url: "https://runbooks.clinical-trials.local/kserve-controller-down"

    - alert: KServeWebhookDown
      expr: up{job="kserve-webhook"} == 0
      for: 1m
      labels:
        severity: critical
        service: kserve-webhook
        component: kserve
      annotations:
        summary: "KServe webhook server is down"
        description: "KServe webhook server has been down for more than 1 minute."
        runbook_url: "https://runbooks.clinical-trials.local/kserve-webhook-down"

    - alert: KServeHighErrorRate
      expr: rate(kserve_request_errors_total[5m]) / rate(kserve_requests_total[5m]) > 0.05
      for: 2m
      labels:
        severity: warning
        service: kserve
        component: kserve
      annotations:
        summary: "KServe high error rate detected"
        description: "KServe error rate is {{ $value | humanizePercentage }} over the last 5 minutes."
        runbook_url: "https://runbooks.clinical-trials.local/kserve-high-error-rate"

    - alert: KServeHighLatency
      expr: histogram_quantile(0.99, rate(kserve_request_duration_seconds_bucket[5m])) > 2
      for: 3m
      labels:
        severity: warning
        service: kserve
        component: kserve
      annotations:
        summary: "KServe high latency detected"
        description: "KServe 99th percentile latency is {{ $value }}s over the last 5 minutes."
        runbook_url: "https://runbooks.clinical-trials.local/kserve-high-latency"

    - alert: InferenceServiceUnhealthy
      expr: kserve_inferenceservice_status_ready{condition="True"} == 0
      for: 2m
      labels:
        severity: critical
        service: inference-service
        component: kserve
      annotations:
        summary: "InferenceService {{ $labels.name }} is unhealthy"
        description: "InferenceService {{ $labels.name }} in namespace {{ $labels.namespace }} is not ready."
        runbook_url: "https://runbooks.clinical-trials.local/inference-service-unhealthy"

    - alert: ModelDeploymentFailed
      expr: increase(kserve_deployment_failures_total[10m]) > 0
      for: 0m
      labels:
        severity: critical
        service: model-deployment
        component: kserve
      annotations:
        summary: "Model deployment failures detected"
        description: "{{ $value }} model deployment failures in the last 10 minutes."
        runbook_url: "https://runbooks.clinical-trials.local/model-deployment-failed"
```

### Knative Serving Alert Rules

```yaml
# knative-alerts.yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: knative-alerts
  namespace: monitoring
  labels:
    prometheus: k8s
    role: alert-rules
spec:
  groups:
  - name: knative-serving.rules
    rules:
    - alert: KnativeControllerDown
      expr: up{job="knative-controller"} == 0
      for: 1m
      labels:
        severity: critical
        service: knative-controller
        component: knative-serving
      annotations:
        summary: "Knative controller is down"
        description: "Knative controller has been down for more than 1 minute."
        runbook_url: "https://runbooks.clinical-trials.local/knative-controller-down"

    - alert: KnativeActivatorDown
      expr: up{job="knative-activator"} == 0
      for: 1m
      labels:
        severity: critical
        service: knative-activator
        component: knative-serving
      annotations:
        summary: "Knative activator is down"
        description: "Knative activator has been down for more than 1 minute."
        runbook_url: "https://runbooks.clinical-trials.local/knative-activator-down"

    - alert: KnativeServiceUnhealthy
      expr: knative_serving_k8s_service_ready{condition="True"} == 0
      for: 2m
      labels:
        severity: warning
        service: knative-service
        component: knative-serving
      annotations:
        summary: "Knative Service {{ $labels.name }} is unhealthy"
        description: "Knative Service {{ $labels.name }} in namespace {{ $labels.namespace }} is not ready."
        runbook_url: "https://runbooks.clinical-trials.local/knative-service-unhealthy"

    - alert: KnativeHighConcurrency
      expr: knative_serving_container_concurrency > knative_serving_container_concurrency_target * 0.8
      for: 5m
      labels:
        severity: warning
        service: knative-service
        component: knative-serving
      annotations:
        summary: "Knative Service high concurrency"
        description: "Knative Service {{ $labels.name }} has high concurrency: {{ $value }}."
        runbook_url: "https://runbooks.clinical-trials.local/knative-high-concurrency"

    - alert: KnativeScalingEvents
      expr: increase(knative_serving_pod_autoscaler_actual_pods[10m]) > 5
      for: 0m
      labels:
        severity: info
        service: knative-autoscaler
        component: knative-serving
      annotations:
        summary: "Knative Service rapid scaling detected"
        description: "Knative Service {{ $labels.name }} has scaled more than 5 times in 10 minutes."
        runbook_url: "https://runbooks.clinical-trials.local/knative-scaling-events"

    - alert: KnativeRevisionFailure
      expr: knative_serving_k8s_service_ready{condition="False"} == 1
      for: 1m
      labels:
        severity: warning
        service: knative-revision
        component: knative-serving
      annotations:
        summary: "Knative Revision {{ $labels.name }} is failing"
        description: "Knative Revision {{ $labels.name }} in namespace {{ $labels.namespace }} is failing."
        runbook_url: "https://runbooks.clinical-trials.local/knative-revision-failure"
```

### Argo Rollouts Alert Rules

```yaml
# argo-rollouts-alerts.yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: argo-rollouts-alerts
  namespace: monitoring
  labels:
    prometheus: k8s
    role: alert-rules
spec:
  groups:
  - name: argo-rollouts.rules
    rules:
    - alert: ArgoRolloutsControllerDown
      expr: up{job="argo-rollouts"} == 0
      for: 1m
      labels:
        severity: critical
        service: argo-rollouts
        component: argo-rollouts
      annotations:
        summary: "Argo Rollouts controller is down"
        description: "Argo Rollouts controller has been down for more than 1 minute."
        runbook_url: "https://runbooks.clinical-trials.local/argo-rollouts-controller-down"

    - alert: RolloutProgressStuck
      expr: argo_rollouts_info{paused="true"} == 1
      for: 10m
      labels:
        severity: warning
        service: rollout
        component: argo-rollouts
      annotations:
        summary: "Rollout {{ $labels.name }} is stuck"
        description: "Rollout {{ $labels.name }} has been paused for more than 10 minutes."
        runbook_url: "https://runbooks.clinical-trials.local/rollout-progress-stuck"

    - alert: RolloutFailed
      expr: argo_rollouts_info{phase="Degraded"} == 1
      for: 1m
      labels:
        severity: critical
        service: rollout
        component: argo-rollouts
      annotations:
        summary: "Rollout {{ $labels.name }} is degraded"
        description: "Rollout {{ $labels.name }} is in degraded state."
        runbook_url: "https://runbooks.clinical-trials.local/rollout-failed"

    - alert: RollbackInitiated
      expr: increase(argo_rollouts_rollbacks_total[5m]) > 0
      for: 0m
      labels:
        severity: warning
        service: rollout
        component: argo-rollouts
      annotations:
        summary: "Rollback initiated for {{ $labels.name }}"
        description: "Rollback has been initiated for rollout {{ $labels.name }}."
        runbook_url: "https://runbooks.clinical-trials.local/rollback-initiated"

    - alert: AnalysisRunFailed
      expr: argo_rollouts_analysis_run_status{status="Failed"} == 1
      for: 1m
      labels:
        severity: warning
        service: analysis
        component: argo-rollouts
      annotations:
        summary: "Analysis run failed for {{ $labels.name }}"
        description: "Analysis run for rollout {{ $labels.name }} has failed."
        runbook_url: "https://runbooks.clinical-trials.local/analysis-run-failed"
```

### Istio Alert Rules

```yaml
# istio-alerts.yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: istio-alerts
  namespace: monitoring
  labels:
    prometheus: k8s
    role: alert-rules
spec:
  groups:
  - name: istio.rules
    rules:
    - alert: IstioPilotDown
      expr: up{job="istio-pilot"} == 0
      for: 1m
      labels:
        severity: critical
        service: istio-pilot
        component: istio
      annotations:
        summary: "Istio Pilot is down"
        description: "Istio Pilot has been down for more than 1 minute."
        runbook_url: "https://runbooks.clinical-trials.local/istio-pilot-down"

    - alert: IstioHighErrorRate
      expr: sum(rate(istio_requests_total{response_code=~"5.."}[5m])) / sum(rate(istio_requests_total[5m])) > 0.05
      for: 2m
      labels:
        severity: warning
        service: istio-mesh
        component: istio
      annotations:
        summary: "Istio high error rate detected"
        description: "Istio mesh error rate is {{ $value | humanizePercentage }} over the last 5 minutes."
        runbook_url: "https://runbooks.clinical-trials.local/istio-high-error-rate"

    - alert: IstioHighLatency
      expr: histogram_quantile(0.99, sum(rate(istio_request_duration_seconds_bucket[5m])) by (le, source_workload, destination_workload)) > 3
      for: 3m
      labels:
        severity: warning
        service: istio-mesh
        component: istio
      annotations:
        summary: "Istio high latency detected"
        description: "Istio 99th percentile latency is {{ $value }}s over the last 5 minutes."
        runbook_url: "https://runbooks.clinical-trials.local/istio-high-latency"

    - alert: ServiceCircuitBreakerOpen
      expr: istio_circuit_breaker_open{destination_service=~".*model.*"} == 1
      for: 1m
      labels:
        severity: critical
        service: model-service
        component: istio
      annotations:
        summary: "Circuit breaker is open for {{ $labels.destination_service }}"
        description: "Circuit breaker is open for service {{ $labels.destination_service }}."
        runbook_url: "https://runbooks.clinical-trials.local/circuit-breaker-open"
```

## Grafana Dashboards

### Level 7 Platform Overview Dashboard

```json
{
  "dashboard": {
    "id": null,
    "title": "Level 7 Platform Engineering Overview",
    "tags": ["level7", "kserve", "knative", "argo-rollouts", "istio"],
    "timezone": "browser",
    "panels": [
      {
        "id": 1,
        "title": "Component Status",
        "type": "stat",
        "targets": [
          {
            "expr": "up{job=~\"kserve.*|knative.*|argo.*|istio.*\"}",
            "legendFormat": "{{job}}"
          }
        ],
        "fieldConfig": {
          "defaults": {
            "mappings": [
              {
                "options": {
                  "1": {
                    "text": "UP",
                    "color": "green"
                  },
                  "0": {
                    "text": "DOWN",
                    "color": "red"
                  }
                },
                "type": "value"
              }
            ]
          }
        },
        "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0}
      },
      {
        "id": 2,
        "title": "Request Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "sum(rate(istio_requests_total{destination_service=~\".*model.*\"}[5m])) by (destination_service)",
            "legendFormat": "{{destination_service}}"
          }
        ],
        "yAxes": [
          {
            "label": "Requests/sec"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 12, "y": 0}
      },
      {
        "id": 3,
        "title": "Error Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "sum(rate(istio_requests_total{destination_service=~\".*model.*\", response_code=~\"5..\"}[5m])) by (destination_service) / sum(rate(istio_requests_total{destination_service=~\".*model.*\"}[5m])) by (destination_service)",
            "legendFormat": "{{destination_service}}"
          }
        ],
        "yAxes": [
          {
            "label": "Error Rate",
            "max": 1,
            "min": 0
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 0, "y": 8}
      },
      {
        "id": 4,
        "title": "Response Time (99th percentile)",
        "type": "graph",
        "targets": [
          {
            "expr": "histogram_quantile(0.99, sum(rate(istio_request_duration_seconds_bucket{destination_service=~\".*model.*\"}[5m])) by (le, destination_service))",
            "legendFormat": "{{destination_service}}"
          }
        ],
        "yAxes": [
          {
            "label": "Response Time (s)"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 12, "y": 8}
      },
      {
        "id": 5,
        "title": "Model Service Health",
        "type": "table",
        "targets": [
          {
            "expr": "kserve_inferenceservice_status_ready",
            "legendFormat": "{{name}} - {{namespace}}"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 0, "y": 16}
      },
      {
        "id": 6,
        "title": "Rollout Status",
        "type": "table",
        "targets": [
          {
            "expr": "argo_rollouts_info",
            "legendFormat": "{{name}} - {{namespace}}"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 12, "y": 16}
      }
    ],
    "time": {
      "from": "now-1h",
      "to": "now"
    },
    "refresh": "30s"
  }
}
```

### KServe Model Serving Dashboard

```json
{
  "dashboard": {
    "id": null,
    "title": "KServe Model Serving",
    "tags": ["kserve", "model-serving"],
    "timezone": "browser",
    "panels": [
      {
        "id": 1,
        "title": "Total Inference Requests",
        "type": "stat",
        "targets": [
          {
            "expr": "sum(rate(kserve_requests_total[5m]))",
            "legendFormat": "Requests/sec"
          }
        ],
        "gridPos": {"h": 4, "w": 6, "x": 0, "y": 0}
      },
      {
        "id": 2,
        "title": "Model Inference Error Rate",
        "type": "stat",
        "targets": [
          {
            "expr": "sum(rate(kserve_request_errors_total[5m])) / sum(rate(kserve_requests_total[5m]))",
            "legendFormat": "Error Rate"
          }
        ],
        "gridPos": {"h": 4, "w": 6, "x": 6, "y": 0}
      },
      {
        "id": 3,
        "title": "Active InferenceServices",
        "type": "stat",
        "targets": [
          {
            "expr": "sum(kserve_inferenceservice_status_ready{condition=\"True\"})",
            "legendFormat": "Ready Services"
          }
        ],
        "gridPos": {"h": 4, "w": 6, "x": 12, "y": 0}
      },
      {
        "id": 4,
        "title": "Failed Deployments",
        "type": "stat",
        "targets": [
          {
            "expr": "sum(increase(kserve_deployment_failures_total[1h]))",
            "legendFormat": "Failed Deployments (1h)"
          }
        ],
        "gridPos": {"h": 4, "w": 6, "x": 18, "y": 0}
      },
      {
        "id": 5,
        "title": "Request Rate by Service",
        "type": "graph",
        "targets": [
          {
            "expr": "sum(rate(kserve_requests_total[5m])) by (inferenceservice)",
            "legendFormat": "{{inferenceservice}}"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 0, "y": 4}
      },
      {
        "id": 6,
        "title": "Response Time Distribution",
        "type": "graph",
        "targets": [
          {
            "expr": "histogram_quantile(0.50, rate(kserve_request_duration_seconds_bucket[5m]))",
            "legendFormat": "50th percentile"
          },
          {
            "expr": "histogram_quantile(0.95, rate(kserve_request_duration_seconds_bucket[5m]))",
            "legendFormat": "95th percentile"
          },
          {
            "expr": "histogram_quantile(0.99, rate(kserve_request_duration_seconds_bucket[5m]))",
            "legendFormat": "99th percentile"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 12, "y": 4}
      }
    ],
    "time": {
      "from": "now-1h",
      "to": "now"
    },
    "refresh": "30s"
  }
}
```

## Deployment Scripts

### Monitoring Stack Deployment

```bash
#!/bin/bash
# deploy-monitoring-stack.sh
# Deploy complete monitoring stack for Level 7

set -euo pipefail

NAMESPACE="monitoring"
HELM_CHART_REPO="prometheus-community"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1"
}

deploy_prometheus() {
    log "🚀 Deploying Prometheus..."
    
    helm repo add $HELM_CHART_REPO https://prometheus-community.github.io/helm-charts
    helm repo update
    
    helm upgrade --install prometheus-stack $HELM_CHART_REPO/kube-prometheus-stack \
        --namespace $NAMESPACE \
        --create-namespace \
        --values - <<EOF
prometheus:
  prometheusSpec:
    serviceMonitorSelectorNilUsesHelmValues: false
    ruleSelectorNilUsesHelmValues: false
    storageSpec:
      volumeClaimTemplate:
        spec:
          storageClassName: standard
          accessModes: ["ReadWriteOnce"]
          resources:
            requests:
              storage: 100Gi
    retention: 15d
    resources:
      requests:
        cpu: 1000m
        memory: 4Gi
      limits:
        cpu: 2000m
        memory: 8Gi

alertmanager:
  enabled: true
  config:
    global:
      smtp_smarthost: 'smtp.company.com:587'
      smtp_from: 'alerts@clinical-trials.local'

grafana:
  enabled: true
  adminPassword: 'admin123'
  persistence:
    enabled: true
    storageClassName: standard
    size: 10Gi
  resources:
    requests:
      cpu: 500m
      memory: 1Gi
    limits:
      cpu: 1000m
      memory: 2Gi
  sidecar:
    datasources:
      enabled: true
    dashboards:
      enabled: true
      provider:
        allowUptime: false

kube-state-metrics:
  enabled: true
  resources:
    requests:
      cpu: 100m
      memory: 256Mi
    limits:
      cpu: 500m
      memory: 512Mi

prometheus-node-exporter:
  enabled: true
  resources:
    requests:
      cpu: 100m
      memory: 128Mi
    limits:
      cpu: 500m
      memory: 256Mi

EOF

    # Wait for Prometheus to be ready
    kubectl wait --for=condition=Available deployment/prometheus-stack-kube-prometheus -n $NAMESPACE --timeout=300s
    log "✅ Prometheus deployed successfully"
}

deploy_service_monitors() {
    log "📊 Deploying ServiceMonitors..."
    
    # KServe ServiceMonitors
    kubectl apply -f monitoring/service-monitors/kserve-servicemonitor.yaml
    
    # Knative ServiceMonitors
    kubectl apply -f monitoring/service-monitors/knative-servicemonitor.yaml
    
    # Argo Rollouts ServiceMonitors
    kubectl apply -f monitoring/service-monitors/argo-rollouts-servicemonitor.yaml
    
    log "✅ ServiceMonitors deployed successfully"
}

deploy_alert_rules() {
    log "🚨 Deploying Alert Rules..."
    
    # KServe Alert Rules
    kubectl apply -f monitoring/alert-rules/kserve-alerts.yaml
    
    # Knative Alert Rules
    kubectl apply -f monitoring/alert-rules/knative-alerts.yaml
    
    # Argo Rollouts Alert Rules
    kubectl apply -f monitoring/alert-rules/argo-rollouts-alerts.yaml
    
    # Istio Alert Rules
    kubectl apply -f monitoring/alert-rules/istio-alerts.yaml
    
    log "✅ Alert Rules deployed successfully"
}

deploy_grafana_dashboards() {
    log "📈 Deploying Grafana Dashboards..."
    
    # Create ConfigMap for dashboards
    kubectl create configmap level7-dashboard \
        --from-file=monitoring/dashboards/level7-overview.json \
        --from-file=monitoring/dashboards/kserve-dashboard.json \
        --namespace $NAMESPACE \
        -o yaml --dry-run=client | kubectl apply -f -
    
    # Configure Grafana to load dashboards
    kubectl patch configmap grafana-dashboard-provider-level7 \
        --namespace $NAMESPACE \
        --patch '{"data":{"dashboards.yaml":"apiVersion: 1\nproviders:\n- name: \"level7\"\n  orgId: 1\n  folder: \"Level 7\"\n  type: file\n  disableDeletion: false\n  editable: true\n  options:\n    path: /var/lib/grafana/dashboards/level7"}}'
    
    log "✅ Grafana Dashboards deployed successfully"
}

configure_alertmanager() {
    log "📢 Configuring Alertmanager..."
    
    # Apply Alertmanager configuration
    kubectl apply -f monitoring/alertmanager/alertmanager-config.yaml
    
    # Restart Alertmanager to apply config
    kubectl rollout restart deployment/prometheus-stack-kube-alertmanager -n $NAMESPACE
    
    log "✅ Alertmanager configured successfully"
}

validate_deployment() {
    log "🔍 Validating monitoring deployment..."
    
    # Check Prometheus
    if kubectl wait --for=condition=Available deployment/prometheus-stack-kube-prometheus -n $NAMESPACE --timeout=300s; then
        log "✅ Prometheus is ready"
    else
        log "❌ Prometheus failed to become ready"
        exit 1
    fi
    
    # Check Grafana
    if kubectl wait --for=condition=Available deployment/prometheus-stack-grafana -n $NAMESPACE --timeout=300s; then
        log "✅ Grafana is ready"
    else
        log "❌ Grafana failed to become ready"
        exit 1
    fi
    
    # Check Alertmanager
    if kubectl wait --for=condition=Available deployment/prometheus-stack-kube-alertmanager -n $NAMESPACE --timeout=300s; then
        log "✅ Alertmanager is ready"
    else
        log "❌ Alertmanager failed to become ready"
        exit 1
    fi
    
    log "🎉 Monitoring stack deployed and validated successfully!"
}

# Main execution
main() {
    log "🚀 Starting Level 7 Monitoring Stack Deployment"
    
    deploy_prometheus
    deploy_service_monitors
    deploy_alert_rules
    deploy_grafana_dashboards
    configure_alertmanager
    validate_deployment
    
    log "📊 Monitoring stack is ready at:"
    log "  Prometheus: http://prometheus.clinical-trials.local"
    log "  Grafana: http://grafana.clinical-trials.local (admin/admin123)"
    log "  Alertmanager: http://alertmanager.clinical-trials.local"
}

main "$@"
```

### Monitoring Health Check Script

```bash
#!/bin/bash
# monitoring-health-check.sh
# Health check for monitoring stack components

NAMESPACE="monitoring"
TIMEOUT=60

check_component_health() {
    local component=$1
    local url=$2
    
    if curl -f -s --max-time $TIMEOUT "$url" > /dev/null; then
        echo "✅ $component is healthy"
        return 0
    else
        echo "❌ $component is unhealthy"
        return 1
    fi
}

check_prometheus() {
    echo "🔍 Checking Prometheus health..."
    check_component_health "Prometheus" "http://prometheus-service.$NAMESPACE.svc.cluster.local:9090/-/healthy"
}

check_grafana() {
    echo "🔍 Checking Grafana health..."
    check_component_health "Grafana" "http://grafana-service.$NAMESPACE.svc.cluster.local:3000/api/health"
}

check_alertmanager() {
    echo "🔍 Checking Alertmanager health..."
    check_component_health "Alertmanager" "http://alertmanager-service.$NAMESPACE.svc.cluster.local:9093/-/healthy"
}

check_metrics_collection() {
    echo "📊 Checking metrics collection..."
    
    # Check if metrics are being collected from KServe
    kserve_metrics=$(curl -s "http://prometheus-service.$NAMESPACE.svc.cluster.local:9090/api/v1/query?query=up{job=\"kserve-controller\"}" | jq -r '.data.result[0].value[1]')
    if [ "$kserve_metrics" = "1" ]; then
        echo "✅ KServe metrics collection is working"
    else
        echo "❌ KServe metrics collection is not working"
    fi
    
    # Check if metrics are being collected from Knative
    knative_metrics=$(curl -s "http://prometheus-service.$NAMESPACE.svc.cluster.local:9090/api/v1/query?query=up{job=\"knative-controller\"}" | jq -r '.data.result[0].value[1]')
    if [ "$knative_metrics" = "1" ]; then
        echo "✅ Knative metrics collection is working"
    else
        echo "❌ Knative metrics collection is not working"
    fi
}

check_alerting() {
    echo "🚨 Checking alerting..."
    
    # Check if alert rules are loaded
    alert_rules=$(curl -s "http://prometheus-service.$NAMESPACE.svc.cluster.local:9090/api/v1/rules" | jq '.data.groups | length')
    echo "📋 Loaded alert rule groups: $alert_rules"
    
    if [ "$alert_rules" -gt 0 ]; then
        echo "✅ Alert rules are loaded"
    else
        echo "❌ No alert rules loaded"
    fi
}

main() {
    echo "🏥 Level 7 Monitoring Stack Health Check"
    echo "======================================="
    
    check_prometheus
    check_grafana
    check_alertmanager
    check_metrics_collection
    check_alerting
    
    echo "======================================="
    echo "Health check completed"
}

main "$@"
```

## Conclusion

This comprehensive monitoring and alerting setup provides complete observability for Level 7 Platform Engineering components. It ensures early detection of issues, proper incident response, and continuous visibility into system health and performance.

The setup includes:
- **Metrics Collection**: Comprehensive Prometheus configuration for all components
- **Alerting**: Intelligent alert rules with proper severity levels and runbooks
- **Visualization**: Grafana dashboards for operational insights
- **Automation**: Deployment and health check scripts for operational efficiency

Regular maintenance and updates to monitoring configurations should be part of the operational cycle to ensure continued effectiveness and coverage of new features and components.