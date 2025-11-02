#!/usr/bin/env python3
"""
Test script to verify Prometheus exporters are working correctly.
This script simulates testing the metrics endpoints.
"""

import requests
import json
import time

def test_metrics_endpoint(service_name, port, path="/metrics"):
    """Test if a service's metrics endpoint is accessible."""
    try:
        url = f"http://localhost:{port}{path}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            print(f"✅ {service_name}: Metrics endpoint accessible")
            # Check if it contains Prometheus metrics
            if "# HELP" in response.text and "# TYPE" in response.text:
                print(f"   ✅ {service_name}: Valid Prometheus metrics format")
                return True
            else:
                print(f"   ⚠️  {service_name}: Response doesn't look like Prometheus metrics")
                return False
        else:
            print(f"❌ {service_name}: HTTP {response.status_code}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"❌ {service_name}: Connection failed - {e}")
        return False

def test_drift_endpoints():
    """Test model serving drift detection endpoints."""
    try:
        # Test drift status endpoint
        url = "http://localhost:8000/monitoring/drift"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Model Serving: Drift status endpoint accessible")
            print(f"   - Drift detection available: {data.get('drift_detection_available', False)}")
            print(f"   - Model name: {data.get('model_name', 'N/A')}")
            return True
        else:
            print(f"❌ Model Serving: Drift status HTTP {response.status_code}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"❌ Model Serving: Drift endpoints connection failed - {e}")
        return False

def main():
    """Main test function."""
    print("🧪 Testing Prometheus Exporters & EvidentlyAI Implementation")
    print("=" * 60)
    
    # Test metrics endpoints
    print("\n📊 Testing Metrics Endpoints:")
    services = [
        ("Model Serving", 8000),
        ("Monitoring Service", 8001),
        ("Kafka Producer", 8000),  # Assuming it runs on 8000
        ("Kafka Consumer", 8000),  # Assuming it runs on 8000
    ]
    
    metrics_results = []
    for service_name, port in services:
        result = test_metrics_endpoint(service_name, port)
        metrics_results.append(result)
    
    # Test drift endpoints
    print("\n🔍 Testing Drift Detection Endpoints:")
    drift_result = test_drift_endpoints()
    
    # Summary
    print("\n📋 Test Summary:")
    print("=" * 60)
    
    metrics_passed = sum(metrics_results)
    total_metrics = len(metrics_results)
    
    print(f"Metrics Endpoints: {metrics_passed}/{total_metrics} passed")
    print(f"Drift Endpoints: {'✅ Passed' if drift_result else '❌ Failed'}")
    
    if metrics_passed == total_metrics and drift_result:
        print("\n🎉 All tests passed! Prometheus exporters and drift detection are ready.")
    else:
        print("\n⚠️  Some tests failed. Check service availability and dependencies.")
        print("\nNext steps:")
        print("1. Ensure all services are running with: docker-compose up --profile <profile>")
        print("2. Install dependencies in Docker images")
        print("3. Check Prometheus configuration")

if __name__ == "__main__":
    main()