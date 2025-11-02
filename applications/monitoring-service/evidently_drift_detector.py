"""
EvidentlyAI-based drift detection service for clinical ML models.
Monitors data drift, concept drift, and data quality issues.
"""

import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import json

import pandas as pd
from evidently import ColumnMapping
from evidently.report import Report
from evidently.metrics import (
    DataDriftTable,
    DatasetDriftMetric,
    ColumnDriftMetric,
    ColumnSummaryMetric
)
from evidently.metric_preset import DataDriftPreset
from evidently.test_suite import TestSuite
from evidently.tests import (
    TestNumberOfDriftedColumns,
    TestShareOfDriftedColumns,
    TestColumnDrift,
    TestColumnValueMin,
    TestColumnValueMax,
    TestColumnValueMean,
    TestColumnValueStd
)

logger = logging.getLogger("evidently-drift-detector")


class EvidentlyDriftDetector:
    """EvidentlyAI-based drift detection for clinical ML models."""
    
    def __init__(self, reference_data: pd.DataFrame, column_mapping: ColumnMapping):
        self.reference_data = reference_data
        self.column_mapping = column_mapping
        self.drift_history: List[Dict[str, Any]] = []
        
        # Define important features for drift monitoring
        self.important_features = [
            'age', 'gender', 'blood_pressure', 'heart_rate', 
            'temperature', 'lab_result_1', 'lab_result_2'
        ]
    
    def detect_data_drift(self, current_data: pd.DataFrame) -> Dict[str, Any]:
        """Detect data drift between reference and current data."""
        
        # Create data drift report
        data_drift_report = Report(metrics=[
            DataDriftPreset()
        ])
        
        data_drift_report.run(
            reference_data=self.reference_data,
            current_data=current_data,
            column_mapping=self.column_mapping
        )
        
        # Create test suite for drift
        drift_test_suite = TestSuite(tests=[
            TestNumberOfDriftedColumns(),
            TestShareOfDriftedColumns(lt=0.3),  # Less than 30% drifted columns
        ])
        
        # Add tests for important features
        for feature in self.important_features:
            if feature in current_data.columns:
                drift_test_suite._add_test(TestColumnDrift(column_name=feature))
        
        drift_test_suite.run(
            reference_data=self.reference_data,
            current_data=current_data,
            column_mapping=self.column_mapping
        )
        
        # Extract results
        drift_result = {
            "timestamp": datetime.utcnow().isoformat(),
            "data_drift": data_drift_report.as_dict(),
            "drift_tests": drift_test_suite.as_dict(),
            "overall_drift_detected": False,
            "drift_score": 0.0,
            "drifted_features": [],
            "alerts": []
        }
        
        # Calculate overall drift score
        drift_metrics = data_drift_report.as_dict()["metrics"]
        for metric in drift_metrics:
            if metric["metric"] == "DatasetDriftMetric":
                drift_result["overall_drift_detected"] = metric["result"]["dataset_drift"]
                drift_result["drift_score"] = metric["result"]["drift_share"]
                break
        
        # Identify drifted features
        for metric in drift_metrics:
            if metric["metric"] == "DataDriftTable":
                for feature_result in metric["result"]["drift_by_columns"].values():
                    if feature_result["drift_detected"]:
                        drift_result["drifted_features"].append({
                            "feature": feature_result["column_name"],
                            "drift_score": feature_result["drift_score"],
                            "statistical_test": feature_result["stattest_name"]
                        })
        
        # Generate alerts
        if drift_result["overall_drift_detected"]:
            drift_result["alerts"].append({
                "level": "WARNING",
                "message": f"Data drift detected with score {drift_result['drift_score']:.3f}"
            })
        
        if len(drift_result["drifted_features"]) > 3:
            drift_result["alerts"].append({
                "level": "CRITICAL",
                "message": f"Multiple features ({len(drift_result['drifted_features'])}) showing drift"
            })
        
        # Store in history
        self.drift_history.append(drift_result)
        
        return drift_result
    
    def detect_concept_drift(self, reference_predictions: List[float], 
                           current_predictions: List[float], 
                           reference_targets: List[float], 
                           current_targets: List[float]) -> Dict[str, Any]:
        """Detect concept drift using prediction distributions."""
        
        # Create DataFrames for concept drift analysis
        reference_df = pd.DataFrame({
            'prediction': reference_predictions,
            'target': reference_targets
        })
        
        current_df = pd.DataFrame({
            'prediction': current_predictions,
            'target': current_targets
        })
        
        # Concept drift report
        concept_drift_report = Report(metrics=[
            ColumnDriftMetric(column_name='prediction'),
            ColumnDriftMetric(column_name='target')
        ])
        
        concept_drift_report.run(
            reference_data=reference_df,
            current_data=current_df,
            column_mapping=self.column_mapping
        )
        
        result = concept_drift_report.as_dict()
        
        concept_drift_result = {
            "timestamp": datetime.utcnow().isoformat(),
            "concept_drift": result,
            "prediction_drift_detected": False,
            "target_drift_detected": False,
            "alerts": []
        }
        
        # Check for prediction drift
        for metric in result["metrics"]:
            if metric["metric"] == "ColumnDriftMetric":
                if metric["result"]["column_name"] == "prediction":
                    concept_drift_result["prediction_drift_detected"] = metric["result"]["drift_detected"]
                elif metric["result"]["column_name"] == "target":
                    concept_drift_result["target_drift_detected"] = metric["result"]["drift_detected"]
        
        # Generate alerts
        if concept_drift_result["prediction_drift_detected"]:
            concept_drift_result["alerts"].append({
                "level": "WARNING",
                "message": "Concept drift detected in model predictions"
            })
        
        if concept_drift_result["target_drift_detected"]:
            concept_drift_result["alerts"].append({
                "level": "CRITICAL",
                "message": "Concept drift detected in target distribution"
            })
        
        return concept_drift_result
    
    def get_drift_summary(self, hours: int = 24) -> Dict[str, Any]:
        """Get drift summary for the last N hours."""
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        
        recent_drift = [
            drift for drift in self.drift_history
            if datetime.fromisoformat(drift["timestamp"]) >= cutoff_time
        ]
        
        if not recent_drift:
            return {"message": "No drift data available for the specified period"}
        
        # Calculate summary statistics
        drift_scores = [drift["drift_score"] for drift in recent_drift]
        drifted_features_count = [len(drift["drifted_features"]) for drift in recent_drift]
        
        return {
            "period_hours": hours,
            "total_checks": len(recent_drift),
            "average_drift_score": sum(drift_scores) / len(drift_scores),
            "max_drift_score": max(drift_scores),
            "average_drifted_features": sum(drifted_features_count) / len(drifted_features_count),
            "critical_alerts": sum(1 for drift in recent_drift 
                                 if any(alert["level"] == "CRITICAL" for alert in drift["alerts"])),
            "warning_alerts": sum(1 for drift in recent_drift 
                                if any(alert["level"] == "WARNING" for alert in drift["alerts"]))
        }


def create_sample_reference_data() -> pd.DataFrame:
    """Create sample reference data for testing."""
    import numpy as np
    
    np.random.seed(42)
    n_samples = 1000
    
    return pd.DataFrame({
        'age': np.random.normal(45, 15, n_samples),
        'gender': np.random.choice([0, 1], n_samples),
        'blood_pressure': np.random.normal(120, 20, n_samples),
        'heart_rate': np.random.normal(72, 12, n_samples),
        'temperature': np.random.normal(98.6, 0.7, n_samples),
        'lab_result_1': np.random.normal(100, 25, n_samples),
        'lab_result_2': np.random.normal(50, 15, n_samples),
        'target': np.random.choice([0, 1], n_samples, p=[0.7, 0.3])
    })


def create_column_mapping() -> ColumnMapping:
    """Create column mapping for EvidentlyAI."""
    return ColumnMapping(
        target='target',
        prediction='prediction',
        numerical_features=['age', 'blood_pressure', 'heart_rate', 'temperature', 'lab_result_1', 'lab_result_2'],
        categorical_features=['gender'],
        task='classification'
    )