#!/usr/bin/env python3
"""
Test script for drift detection API endpoints.
"""

import requests
import json
import time
from evidently_drift_detector import create_sample_reference_data

# Base URL for the monitoring service
BASE_URL = "http://localhost:8000"

def test_drift_detection():
    """Test the drift detection endpoint."""
    
    # Create sample current data
    current_data = create_sample_reference_data()
    
    # Prepare request data
    request_data = {
        "data": current_data.to_dict(orient="records")
    }
    
    try:
        response = requests.post(f"{BASE_URL}/detect-drift", json=request_data)
        
        if response.status_code == 200:
            result = response.json()
            print("✓ Drift detection successful")
            print(f"  - Drift detected: {result['drift_detected']}")
            print(f"  - Drift score: {result['drift_score']:.3f}")
            print(f"  - Drifted features: {len(result['drifted_features'])}")
            print(f"  - Alerts: {len(result['alerts'])}")
            return True
        else:
            print(f"✗ Drift detection failed: {response.status_code}")
            print(f"  Response: {response.text}")
            return False
    except Exception as e:
        print(f"✗ Drift detection error: {e}")
        return False

def test_drift_summary():
    """Test the drift summary endpoint."""
    
    try:
        response = requests.get(f"{BASE_URL}/drift-summary?hours=24")
        
        if response.status_code == 200:
            result = response.json()
            print("✓ Drift summary successful")
            print(f"  - Status: {result['status']}")
            if result['status'] == 'success':
                summary = result['summary']
                if 'message' in summary:
                    print(f"  - Message: {summary['message']}")
                else:
                    print(f"  - Total checks: {summary.get('total_checks', 0)}")
                    print(f"  - Average drift score: {summary.get('average_drift_score', 0):.3f}")
            return True
        else:
            print(f"✗ Drift summary failed: {response.status_code}")
            print(f"  Response: {response.text}")
            return False
    except Exception as e:
        print(f"✗ Drift summary error: {e}")
        return False

def test_concept_drift():
    """Test the concept drift detection endpoint."""
    
    # Sample prediction data
    request_data = {
        "reference_predictions": [0.1, 0.2, 0.3, 0.4, 0.5],
        "current_predictions": [0.15, 0.25, 0.35, 0.45, 0.55],
        "reference_targets": [0, 1, 0, 1, 0],
        "current_targets": [0, 1, 0, 1, 0]
    }
    
    try:
        response = requests.post(f"{BASE_URL}/detect-concept-drift", json=request_data)
        
        if response.status_code == 200:
            result = response.json()
            print("✓ Concept drift detection successful")
            print(f"  - Status: {result['status']}")
            if result['status'] == 'success':
                drift_result = result['result']
                print(f"  - Prediction drift: {drift_result['prediction_drift_detected']}")
                print(f"  - Target drift: {drift_result['target_drift_detected']}")
            return True
        else:
            print(f"✗ Concept drift detection failed: {response.status_code}")
            print(f"  Response: {response.text}")
            return False
    except Exception as e:
        print(f"✗ Concept drift detection error: {e}")
        return False

if __name__ == "__main__":
    print("Testing EvidentlyAI Drift Detection API...")
    print("=" * 50)
    
    # Note: The monitoring service needs to be running for these tests
    print("\nNote: Run the monitoring service first:")
    print("  cd applications/monitoring-service")
    print("  uvicorn main:app --reload --port 8000")
    print("\nThen run this test script in another terminal.")
    
    # Uncomment the following lines when the service is running:
    # test_drift_detection()
    # test_drift_summary()
    # test_concept_drift()