# Progressive Delivery Runbook

## Overview
This runbook covers the operational procedures for managing progressive delivery deployments using Argo Rollouts and Istio service mesh.

## Key Components
- **Argo Rollouts**: Progressive deployment orchestration
- **Istio Service Mesh**: Traffic routing and mTLS security
- **Prometheus**: Metrics collection and analysis
- **Analysis Templates**: Automated validation of deployments

## Progressive Delivery Strategies

### Canary Deployment
**Use Case**: Gradual rollout with traffic shifting

**Steps**:
1. **10% Traffic**: Basic health checks and latency validation
2. **25% Traffic**: SLO compliance and resource utilization
3. **50% Traffic**: Business metrics and data quality
4. **75% Traffic**: Comprehensive validation
5. **100% Traffic**: Full promotion

**Commands**:
```bash
# Check rollout status
kubectl argo rollouts get rollout clinical-gateway-progressive -n clinical-mlops

# Promote to next step
kubectl argo rollouts promote clinical-gateway-progressive -n clinical-mlops

# Abort rollout
kubectl argo rollouts abort clinical-gateway-progressive -n clinical-mlops

# Retry failed analysis
kubectl argo rollouts retry clinical-gateway-progressive -n clinical-mlops
```

### Blue-Green Deployment
**Use Case**: Zero-downtime deployments with instant rollback

**Steps**:
1. **Preview Environment**: Deploy to preview service
2. **Pre-Promotion Analysis**: Validate data quality and resources
3. **Traffic Switch**: Switch from active to preview
4. **Post-Promotion Analysis**: Validate performance in production

**Commands**:
```bash
# Check blue-green status
kubectl argo rollouts get rollout data-pipeline-progressive -n clinical-mlops

# Promote preview to active
kubectl argo rollouts promote data-pipeline-progressive -n clinical-mlops

# Rollback to previous version
kubectl argo rollouts undo data-pipeline-progressive -n clinical-mlops
```

## mTLS Security Operations

### Verify mTLS Configuration
```bash
# Check PeerAuthentication policies
kubectl get peerauthentication -n clinical-mlops

# Check DestinationRule mTLS settings
kubectl get destinationrule -n clinical-mlops

# Verify mTLS status
istioctl authn tls-check clinical-gateway.clinical-mlops.svc.cluster.local
```

### Troubleshooting mTLS Issues
1. **Check Certificate Status**:
   ```bash
   kubectl get secrets -n istio-system | grep cacerts
   ```

2. **Verify Service Communication**:
   ```bash
   istioctl proxy-status
   istioctl proxy-config endpoint clinical-gateway-<pod> -n clinical-mlops
   ```

3. **Check mTLS Enforcement**:
   ```bash
   istioctl authn tls-check clinical-gateway.clinical-mlops.svc.cluster.local
   ```

## Analysis Template Operations

### Available Analysis Templates
- `model-performance-analysis`: ML model accuracy and latency
- `data-drift-analysis`: Data distribution changes
- `business-metrics-analysis`: Business impact validation
- `slo-compliance-analysis`: Service level objective validation
- `resource-utilization-analysis`: Resource consumption monitoring

### Custom Analysis Template Creation
```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: custom-analysis
  namespace: clinical-mlops
spec:
  args:
  - name: service-name
  - name: threshold
    value: "0.95"
  metrics:
  - name: custom-metric
    interval: 30s
    count: 10
    successCondition: result[0] >= {{args.threshold}}
    provider:
      prometheus:
        address: http://prometheus:9090
        query: |
          custom_metric{service="{{args.service-name}}"}
```

## Emergency Procedures

### Immediate Rollback
```bash
# For canary deployments
kubectl argo rollouts abort <rollout-name> -n clinical-mlops

# For blue-green deployments
kubectl argo rollouts undo <rollout-name> -n clinical-mlops

# Force traffic back to stable
kubectl patch virtualservice <vs-name> -n clinical-mlops --type=merge -p '{"spec":{"http":[{"route":[{"destination":{"host":"stable-service"},"weight":100}]}]}}'
```

### Disable mTLS Temporarily
```bash
# Switch to PERMISSIVE mode
kubectl patch peerauthentication default -n clinical-mlops --type=merge -p '{"spec":{"mtls":{"mode":"PERMISSIVE"}}}'
```

## Monitoring and Alerting

### Key Metrics to Monitor
- **Rollout Progress**: `argo_rollouts_rollout_phase`
- **Analysis Results**: `argo_rollouts_analysis_run_metric_phase`
- **Traffic Distribution**: `istio_requests_total`
- **mTLS Status**: `istio_tcp_connections_closed_total`

### Alerting Rules
- **Failed Analysis**: Analysis run fails for critical service
- **Rollout Stalled**: Rollout stuck in progress for >30 minutes
- **mTLS Violations**: Services communicating without mTLS
- **Traffic Imbalance**: Significant deviation from expected traffic split

## Best Practices

1. **Start Small**: Begin with 5-10% traffic for new deployments
2. **Monitor Closely**: Watch metrics during each rollout phase
3. **Set Conservative Thresholds**: Use lower thresholds for critical services
4. **Plan Rollback**: Always have rollback procedures ready
5. **Document Changes**: Keep deployment logs and analysis results
6. **Test in Staging**: Validate analysis templates in non-production first

## Troubleshooting Common Issues

### Rollout Stuck in Progress
1. Check analysis run status
2. Verify Prometheus metrics availability
3. Check Istio virtual service configuration
4. Verify service health and readiness

### Analysis Failures
1. Check Prometheus query syntax
2. Verify metric availability
3. Adjust success thresholds if needed
4. Check network connectivity to Prometheus

### mTLS Connection Issues
1. Verify PeerAuthentication policies
2. Check DestinationRule configurations
3. Validate certificate validity
4. Check Istio proxy status

## References
- [Argo Rollouts Documentation](https://argoproj.github.io/argo-rollouts/)
- [Istio mTLS Configuration](https://istio.io/latest/docs/tasks/security/authentication/authn-policy/)
- [Prometheus Querying](https://prometheus.io/docs/prometheus/latest/querying/basics/)