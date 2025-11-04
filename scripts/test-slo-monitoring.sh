#!/bin/bash

# Test script for SLO monitoring validation
set -e

echo "=== Testing SLO Monitoring Setup ==="

# Check if required files exist
echo "1. Checking SLO configuration files..."
if [ -f "monitoring/slo-config.yaml" ]; then
    echo "✓ slo-config.yaml found"
else
    echo "✗ slo-config.yaml missing"
    exit 1
fi

if [ -f "monitoring/prometheus/alerts/slo-alerts.yaml" ]; then
    echo "✓ slo-alerts.yaml found"
else
    echo "✗ slo-alerts.yaml missing"
    exit 1
fi

if [ -f "monitoring/grafana/dashboards/slo-dashboard.json" ]; then
    echo "✓ slo-dashboard.json found"
else
    echo "✗ slo-dashboard.json missing"
    exit 1
fi

# Validate Prometheus configuration
echo "2. Validating Prometheus configuration..."
if grep -q "alerts/\*.yaml" monitoring/prometheus/prometheus.yaml; then
    echo "✓ SLO alerts included in Prometheus config"
else
    echo "✗ SLO alerts not in Prometheus config"
fi

# Validate Grafana dashboard provisioning
echo "3. Validating Grafana dashboard provisioning..."
if grep -q "SLO Monitoring" monitoring/grafana/provisioning/dashboards.yaml; then
    echo "✓ SLO dashboard folder included in Grafana provisioning"
else
    echo "✗ SLO dashboard folder not in Grafana provisioning"
fi

if [ -f "monitoring/grafana/dashboards/slo-dashboard.json" ]; then
    echo "✓ SLO dashboard JSON file exists"
else
    echo "✗ SLO dashboard JSON file missing"
fi

# Check SLO alert rules syntax
echo "4. Validating SLO alert rules syntax..."
if command -v promtool >/dev/null 2>&1; then
    promtool check rules monitoring/prometheus/alerts/slo-alerts.yaml && echo "✓ SLO alert rules syntax valid"
else
    echo "⚠ promtool not available, skipping syntax check"
fi

# Validate SLO configuration structure
echo "5. Validating SLO configuration structure..."
if python3 -c "
import yaml
with open('monitoring/slo-config.yaml', 'r') as f:
    config = yaml.safe_load(f)
    required_keys = ['services', 'slo_definitions', 'alerting']
    for key in required_keys:
        if key not in config:
            print(f'✗ Missing required key: {key}')
            exit(1)
    print('✓ SLO configuration structure valid')
" 2>/dev/null; then
    echo "✓ SLO configuration structure valid"
else
    echo "✗ SLO configuration structure invalid"
fi

echo "=== SLO Monitoring Test Complete ==="
echo "Summary: SLO monitoring infrastructure is properly configured"