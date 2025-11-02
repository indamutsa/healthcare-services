"""
Feast Feature Store Initialization Script
Sets up Feast repository and applies feature definitions
"""

import os
import sys
from pathlib import Path

# Add current directory to Python path
sys.path.insert(0, os.path.dirname(__file__))

def init_feast_repository():
    """Initialize Feast repository with feature definitions."""
    print("Initializing Feast Feature Store...")
    
    # Set MinIO S3 credentials for Feast
    os.environ["AWS_ACCESS_KEY_ID"] = "minioadmin"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "minioadmin"
    os.environ["AWS_ENDPOINT_URL"] = "http://localhost:9000"
    
    # Use current directory
    current_dir = Path(__file__).parent
    
    # Apply feature definitions
    from feast import FeatureStore
    
    try:
        # Initialize feature store
        fs = FeatureStore(repo_path=str(current_dir))
        
        # Apply feature definitions
        from feature_definitions import (
            patient, vitals_source, labs_source, meds_source, adverse_source,
            temporal_features_view, lab_features_view, medication_features_view,
            patient_context_view, derived_features_view, adverse_events_view,
            ml_training_features, real_time_features
        )
        
        # Apply objects without schema inference
        objects_to_apply = [
            patient, vitals_source, labs_source, meds_source, adverse_source,
            temporal_features_view, lab_features_view, medication_features_view,
            patient_context_view, derived_features_view, adverse_events_view,
            ml_training_features, real_time_features
        ]
        
        # Apply with partial inference disabled
        fs.apply(objects_to_apply, partial=False)
        
        print("✓ Feast feature store initialized successfully")
        print(f"  Registry: {fs.config.registry}")
        print(f"  Online Store: Redis")
        
        return fs
        
    except Exception as e:
        print(f"✗ Failed to initialize Feast: {e}")
        raise

if __name__ == "__main__":
    init_feast_repository()