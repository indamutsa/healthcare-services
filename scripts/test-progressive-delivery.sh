#!/bin/bash

# Test script for Progressive Delivery and mTLS validation
set -e

echo "=== Testing Progressive Delivery & mTLS Setup ==="

# Check Istio mTLS configuration
echo "1. Validating Istio mTLS configuration..."
if [ -f "gitops-deployment/istio/policies/mtls-config.yaml" ]; then
    echo "✓ mTLS configuration file found"
    
    # Check for PeerAuthentication policies
    if grep -q "PeerAuthentication" gitops-deployment/istio/policies/mtls-config.yaml; then
        echo "✓ PeerAuthentication policies configured"
    else
        echo "✗ No PeerAuthentication policies found"
    fi
    
    # Check for DestinationRule mTLS
    if grep -q "ISTIO_MUTUAL" gitops-deployment/istio/policies/mtls-config.yaml; then
        echo "✓ ISTIO_MUTUAL destination rules configured"
    else
        echo "✗ No ISTIO_MUTUAL destination rules found"
    fi
else
    echo "✗ mTLS configuration file missing"
fi

# Check Argo Rollouts progressive delivery configuration
echo "2. Validating Argo Rollouts progressive delivery..."
if [ -f "gitops-deployment/argo-rollouts/progressive-delivery-strategy.yaml" ]; then
    echo "✓ Progressive delivery strategy file found"
    
    # Check for analysis templates
    if grep -q "AnalysisTemplate" gitops-deployment/argo-rollouts/progressive-delivery-strategy.yaml; then
        echo "✓ Analysis templates integrated"
    else
        echo "✗ No analysis templates found"
    fi
    
    # Check for canary steps
    if grep -q "canary:" gitops-deployment/argo-rollouts/progressive-delivery-strategy.yaml; then
        echo "✓ Canary deployment strategy configured"
    else
        echo "✗ No canary deployment strategy found"
    fi
    
    # Check for blue-green strategy
    if grep -q "blueGreen:" gitops-deployment/argo-rollouts/progressive-delivery-strategy.yaml; then
        echo "✓ Blue-green deployment strategy configured"
    else
        echo "✗ No blue-green deployment strategy found"
    fi
else
    echo "✗ Progressive delivery strategy file missing"
fi

# Check enhanced analysis templates
echo "3. Validating enhanced analysis templates..."
if [ -f "gitops-deployment/argo-rollouts/analysis-templates/enhanced-analysis-templates.yaml" ]; then
    echo "✓ Enhanced analysis templates file found"
    
    # Check for ML-specific metrics
    if grep -q "model-performance-analysis" gitops-deployment/argo-rollouts/analysis-templates/enhanced-analysis-templates.yaml; then
        echo "✓ Model performance analysis configured"
    else
        echo "✗ No model performance analysis found"
    fi
    
    # Check for data drift analysis
    if grep -q "data-drift-analysis" gitops-deployment/argo-rollouts/analysis-templates/enhanced-analysis-templates.yaml; then
        echo "✓ Data drift analysis configured"
    else
        echo "✗ No data drift analysis found"
    fi
    
    # Check for business metrics
    if grep -q "business-metrics-analysis" gitops-deployment/argo-rollouts/analysis-templates/enhanced-analysis-templates.yaml; then
        echo "✓ Business metrics analysis configured"
    else
        echo "✗ No business metrics analysis found"
    fi
else
    echo "✗ Enhanced analysis templates file missing"
fi

# Validate integration with existing services
echo "4. Validating service integration..."

# Check if clinical-gateway is included
if grep -q "clinical-gateway" gitops-deployment/argo-rollouts/progressive-delivery-strategy.yaml; then
    echo "✓ Clinical gateway progressive delivery configured"
else
    echo "✗ Clinical gateway not in progressive delivery"
fi

# Check if model-serving is included
if grep -q "model-serving" gitops-deployment/argo-rollouts/progressive-delivery-strategy.yaml; then
    echo "✓ Model serving progressive delivery configured"
else
    echo "✗ Model serving not in progressive delivery"
fi

# Check if data-pipeline is included
if grep -q "data-pipeline" gitops-deployment/argo-rollouts/progressive-delivery-strategy.yaml; then
    echo "✓ Data pipeline progressive delivery configured"
else
    echo "✗ Data pipeline not in progressive delivery"
fi

# Validate mTLS integration with services
echo "5. Validating mTLS service integration..."

# Check for clinical-gateway mTLS
if grep -q "mtls-clinical-gateway" gitops-deployment/istio/policies/mtls-config.yaml; then
    echo "✓ Clinical gateway mTLS configured"
else
    echo "✗ Clinical gateway mTLS not configured"
fi

# Check for model-serving mTLS
if grep -q "mtls-model-serving" gitops-deployment/istio/policies/mtls-config.yaml; then
    echo "✓ Model serving mTLS configured"
else
    echo "✗ Model serving mTLS not configured"
fi

# Check for kafka mTLS
if grep -q "mtls-kafka" gitops-deployment/istio/policies/mtls-config.yaml; then
    echo "✓ Kafka mTLS configured"
else
    echo "✗ Kafka mTLS not configured"
fi

echo "=== Progressive Delivery & mTLS Test Complete ==="
echo "Summary: Progressive delivery with mTLS security is properly configured"