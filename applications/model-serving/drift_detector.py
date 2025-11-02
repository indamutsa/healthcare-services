"""
EvidentlyAI drift detection for clinical model serving.
"""

import logging
import pandas as pd
from typing import Dict, List, Optional, Any
from prometheus_client import Gauge

# Try to import evidently, but don't fail if not available
# This allows the application to start even if evidently is not installed
try:
    from evidently.report import Report
    from evidently.metric_preset import DataDriftPreset, TargetDriftPreset
    from evidently.metrics import DatasetDriftMetric
    EVIDENTLY_AVAILABLE = True
except ImportError:
    EVIDENTLY_AVAILABLE = False
    logging.warning("EvidentlyAI not available. Drift detection will be disabled.")

logger = logging.getLogger("model-serving")

# Prometheus metrics for drift detection
DATA_DRIFT_SCORE = Gauge(
    'model_data_drift_score',
    'Data drift score (0-1, higher means more drift)',
    ['model_name']
)

TARGET_DRIFT_SCORE = Gauge(
    'model_target_drift_score', 
    'Target drift score (0-1, higher means more drift)',
    ['model_name']
)

DATASET_DRIFT_SCORE = Gauge(
    'model_dataset_drift_score',
    'Dataset drift score (0-1, higher means more drift)',
    ['model_name']
)


class DriftDetector:
    """
    Drift detection using EvidentlyAI for monitoring model performance.
    """
    
    def __init__(self, model_name: str, reference_data: pd.DataFrame):
        """
        Initialize drift detector with reference data.
        
        Args:
            model_name: Name of the model being monitored
            reference_data: Reference dataset for drift comparison
        """
        self.model_name = model_name
        self.reference_data = reference_data
        self.drift_threshold = 0.1  # 10% drift threshold
        
        if not EVIDENTLY_AVAILABLE:
            logger.warning("EvidentlyAI not available. Drift detection disabled.")
    
    def detect_data_drift(self, current_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Detect data drift between reference and current data.
        
        Args:
            current_data: Current batch of data to compare
            
        Returns:
            Dictionary with drift metrics and alerts
        """
        if not EVIDENTLY_AVAILABLE or current_data.empty:
            return {
                "drift_detected": False,
                "drift_score": 0.0,
                "alert": False,
                "message": "Drift detection not available or no data"
            }
        
        try:
            # Create data drift report
            data_drift_report = Report(metrics=[DataDriftPreset()])
            data_drift_report.run(
                reference_data=self.reference_data,
                current_data=current_data
            )
            
            # Extract drift metrics
            drift_result = data_drift_report.as_dict()
            drift_score = self._extract_drift_score(drift_result)
            
            # Update Prometheus metrics
            DATA_DRIFT_SCORE.labels(model_name=self.model_name).set(drift_score)
            
            # Check for drift alert
            drift_detected = drift_score > self.drift_threshold
            
            return {
                "drift_detected": drift_detected,
                "drift_score": drift_score,
                "alert": drift_detected,
                "message": f"Data drift detected: {drift_score:.3f}" if drift_detected else "No significant data drift"
            }
            
        except Exception as e:
            logger.error(f"Error in data drift detection: {str(e)}")
            return {
                "drift_detected": False,
                "drift_score": 0.0,
                "alert": False,
                "message": f"Drift detection error: {str(e)}"
            }
    
    def detect_target_drift(self, reference_targets: pd.Series, current_targets: pd.Series) -> Dict[str, Any]:
        """
        Detect target drift between reference and current targets.
        
        Args:
            reference_targets: Reference target values
            current_targets: Current target values
            
        Returns:
            Dictionary with target drift metrics
        """
        if not EVIDENTLY_AVAILABLE or current_targets.empty:
            return {
                "drift_detected": False,
                "drift_score": 0.0,
                "alert": False,
                "message": "Target drift detection not available or no data"
            }
        
        try:
            # Create target drift report
            target_drift_report = Report(metrics=[TargetDriftPreset()])
            
            # Prepare dataframes for evidently
            ref_df = pd.DataFrame({'target': reference_targets})
            curr_df = pd.DataFrame({'target': current_targets})
            
            target_drift_report.run(
                reference_data=ref_df,
                current_data=curr_df
            )
            
            # Extract drift metrics
            drift_result = target_drift_report.as_dict()
            drift_score = self._extract_drift_score(drift_result)
            
            # Update Prometheus metrics
            TARGET_DRIFT_SCORE.labels(model_name=self.model_name).set(drift_score)
            
            # Check for drift alert
            drift_detected = drift_score > self.drift_threshold
            
            return {
                "drift_detected": drift_detected,
                "drift_score": drift_score,
                "alert": drift_detected,
                "message": f"Target drift detected: {drift_score:.3f}" if drift_detected else "No significant target drift"
            }
            
        except Exception as e:
            logger.error(f"Error in target drift detection: {str(e)}")
            return {
                "drift_detected": False,
                "drift_score": 0.0,
                "alert": False,
                "message": f"Target drift detection error: {str(e)}"
            }
    
    def detect_dataset_drift(self, current_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Detect overall dataset drift.
        
        Args:
            current_data: Current dataset to compare
            
        Returns:
            Dictionary with dataset drift metrics
        """
        if not EVIDENTLY_AVAILABLE or current_data.empty:
            return {
                "drift_detected": False,
                "drift_score": 0.0,
                "alert": False,
                "message": "Dataset drift detection not available or no data"
            }
        
        try:
            # Create dataset drift report
            dataset_drift_report = Report(metrics=[DatasetDriftMetric()])
            dataset_drift_report.run(
                reference_data=self.reference_data,
                current_data=current_data
            )
            
            # Extract drift metrics
            drift_result = dataset_drift_report.as_dict()
            drift_score = self._extract_drift_score(drift_result)
            
            # Update Prometheus metrics
            DATASET_DRIFT_SCORE.labels(model_name=self.model_name).set(drift_score)
            
            # Check for drift alert
            drift_detected = drift_score > self.drift_threshold
            
            return {
                "drift_detected": drift_detected,
                "drift_score": drift_score,
                "alert": drift_detected,
                "message": f"Dataset drift detected: {drift_score:.3f}" if drift_detected else "No significant dataset drift"
            }
            
        except Exception as e:
            logger.error(f"Error in dataset drift detection: {str(e)}")
            return {
                "drift_detected": False,
                "drift_score": 0.0,
                "alert": False,
                "message": f"Dataset drift detection error: {str(e)}"
            }
    
    def _extract_drift_score(self, drift_result: Dict) -> float:
        """
        Extract drift score from Evidently report.
        
        Args:
            drift_result: Evidently report as dictionary
            
        Returns:
            Drift score (0-1)
        """
        try:
            # Extract drift score from evidently report structure
            metrics = drift_result.get('metrics', [])
            for metric in metrics:
                if 'dataset_drift' in metric:
                    return metric['dataset_drift'].get('drift_score', 0.0)
                elif 'drift_score' in metric:
                    return metric['drift_score']
            return 0.0
        except Exception as e:
            logger.warning(f"Could not extract drift score: {str(e)}")
            return 0.0


def create_sample_reference_data() -> pd.DataFrame:
    """
    Create sample reference data for drift detection.
    In production, this would load from a reference dataset.
    """
    import numpy as np
    
    # Create synthetic reference data
    np.random.seed(42)
    n_samples = 1000
    
    data = {
        'age': np.random.normal(45, 15, n_samples),
        'blood_pressure': np.random.normal(120, 20, n_samples),
        'heart_rate': np.random.normal(72, 10, n_samples),
        'temperature': np.random.normal(98.6, 0.5, n_samples),
        'lab_result_1': np.random.normal(100, 15, n_samples),
        'lab_result_2': np.random.normal(50, 10, n_samples),
        'target': np.random.binomial(1, 0.1, n_samples)  # Adverse event indicator
    }
    
    return pd.DataFrame(data)