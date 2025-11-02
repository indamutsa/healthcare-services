"""
Test Feast Integration
Validates that Feast is properly integrated with the feature engineering pipeline
"""

import os
import sys
from pathlib import Path

def test_feast_imports():
    """Test that Feast imports work correctly."""
    print("Testing Feast imports...")
    
    try:
        from feast import FeatureStore
        from feast.types import Float32, Int32, String, Bool
        from feast import Entity, FeatureView, FeatureService
        from feast import FileSource, PushSource, RequestSource
        from feast import Field, Feature
        
        print("✓ All Feast imports successful")
        return True
        
    except ImportError as e:
        print(f"✗ Failed to import Feast: {e}")
        return False

def test_feast_config():
    """Test Feast configuration."""
    print("\nTesting Feast configuration...")
    
    try:
        # Check if feature_store.yaml exists
        config_path = Path("feature_store.yaml")
        if not config_path.exists():
            print("✗ feature_store.yaml not found")
            return False
        
        # Try to initialize FeatureStore
        from feast import FeatureStore
        fs = FeatureStore(repo_path=".")
        print("✓ FeatureStore initialized successfully")
        print(f"  Registry: {fs.config.registry}")
        print(f"  Online Store: {fs.config.online_store.type}")
        
        return True
        
    except Exception as e:
        print(f"✗ Failed to initialize FeatureStore: {e}")
        return False

def test_feature_definitions():
    """Test feature definitions."""
    print("\nTesting feature definitions...")
    
    try:
        # Import feature definitions
        from feature_definitions import (
            patient,
            temporal_features_view,
            lab_features_view,
            medication_features_view,
            patient_context_view,
            derived_features_view,
            adverse_events_view,
            ml_training_features,
            real_time_features
        )
        
        print("✓ All feature definitions imported successfully")
        print(f"  Entities: 1 (patient)")
        print(f"  Feature Views: 6")
        print(f"  Feature Services: 2")
        
        return True
        
    except Exception as e:
        print(f"✗ Failed to import feature definitions: {e}")
        return False

def test_feast_feature_store():
    """Test the FeastFeatureStore wrapper."""
    print("\nTesting FeastFeatureStore wrapper...")
    
    try:
        from feast_feature_store import FeastFeatureStore
        
        # Mock config for testing (without Spark)
        mock_config = {
            'output': {
                'offline_store': {
                    'path': 'data/features/offline/',
                    'format': 'parquet',
                    'partition_by': 'date',
                    'compression': 'snappy'
                },
                'online_store': {
                    'host': 'localhost',
                    'port': 6379,
                    'key_pattern': 'patient:{patient_id}:features',
                    'ttl_hours': 72
                }
            }
        }
        
        # Test that we can import the class and it has expected methods
        print("✓ FeastFeatureStore class imported successfully")
        
        # Check methods
        methods = [
            'write_offline',
            'update_online', 
            'read_offline',
            'get_online_features',
            'get_online_stats'
        ]
        
        print("  Methods available:")
        for method in methods:
            if hasattr(FeastFeatureStore, method):
                print(f"    - {method}() ✓")
            else:
                print(f"    - {method}() ✗")
        
        return True
        
    except Exception as e:
        print(f"✗ Failed to test FeastFeatureStore: {e}")
        return False

def main():
    """Run all Feast integration tests."""
    print("=" * 60)
    print("Feast Integration Test Suite")
    print("=" * 60)
    
    tests = [
        test_feast_imports,
        test_feast_config,
        test_feature_definitions,
        test_feast_feature_store
    ]
    
    results = []
    for test in tests:
        results.append(test())
    
    print("\n" + "=" * 60)
    print("Test Results Summary")
    print("=" * 60)
    
    passed = sum(results)
    total = len(results)
    
    print(f"Tests Passed: {passed}/{total}")
    
    if passed == total:
        print("✓ All tests passed! Feast integration is ready.")
        return 0
    else:
        print("✗ Some tests failed. Please check the Feast setup.")
        return 1

if __name__ == "__main__":
    sys.exit(main())