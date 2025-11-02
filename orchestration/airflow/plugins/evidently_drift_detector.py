"""
Evidently Drift Detection Integration
Advanced drift detection with Population Stability Index and Kolmogorov-Smirnov tests
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, List, Tuple
import logging
import json
import time
from datetime import datetime
import requests
from scipy import stats
from evidently.report import Report
from evidently.metric_preset import DataDriftPreset, TargetDriftPreset
from evidently.dashboard import Dashboard
from evidently.profile_column import ColumnProfile

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EvidentlyDriftDetector:
    """
    Advanced drift detection using Evidently for clinical trials data
    """
    
    def __init__(self, reference_data_path: str, current_data_path: str):
        self.reference_data_path = reference_data_path
        self.current_data_path = current_data_path
        self.drift_metrics = {}
        self.analysis_results = {}
    
    def load_data(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Load reference and current data"""
        try:
            # Load reference data (baseline)
            if self.reference_data_path.startswith('s3://'):
                import s3fs
                fs = s3fs.S3FileSystem(
                    client_kwargs={'endpoint_url': 'http://minio:9000'},
                    key='minioadmin',
                    secret='minioadmin'
                )
                with fs.open(self.reference_data_path) as f:
                    reference_data = pd.read_csv(f)
            else:
                reference_data = pd.read_csv(self.reference_data_path)
            
            # Load current data
            if self.current_data_path.startswith('s3://'):
                with fs.open(self.current_data_path) as f:
                    current_data = pd.read_csv(f)
            else:
                current_data = pd.read_csv(self.current_data_path)
            
            logger.info(f"Loaded reference data: {reference_data.shape}")
            logger.info(f"Loaded current data: {current_data.shape}")
            
            return reference_data, current_data
            
        except Exception as e:
            logger.error(f"Error loading data: {e}")
            raise e
    
    def calculate_psi(self, reference_col: np.ndarray, current_col: np.ndarray, bins: int = 10) -> float:
        """
        Calculate Population Stability Index (PSI)
        
        PSI formula: PSI = sum((E_i - A_i) * ln(E_i / A_i))
        where A_i = expected frequency, E_i = actual frequency
        """
        try:
            # Define bin edges
            min_val = min(np.min(reference_col), np.min(current_col))
            max_val = max(np.max(reference_col), np.max(current_col))
            bin_edges = np.linspace(min_val, max_val, bins + 1)
            
            # Calculate frequencies for reference and current data
            ref_freq, _ = np.histogram(reference_col, bins=bin_edges)
            curr_freq, _ = np.histogram(current_col, bins=bin_edges)
            
            # Normalize to get proportions
            ref_prop = ref_freq / len(reference_col)
            curr_prop = curr_freq / len(current_col)
            
            # Add small constant to avoid division by zero
            ref_prop = np.where(ref_prop == 0, 0.0001, ref_prop)
            curr_prop = np.where(curr_prop == 0, 0.0001, curr_prop)
            
            # Calculate PSI
            psi = np.sum((curr_prop - ref_prop) * np.log(curr_prop / ref_prop))
            
            return float(psi)
            
        except Exception as e:
            logger.error(f"Error calculating PSI: {e}")
            return 0.0
    
    def calculate_ks_statistic(self, reference_col: np.ndarray, current_col: np.ndarray) -> float:
        """
        Calculate Kolmogorov-Smirnov statistic
        
        KS formula: KS = sup_x |F_ref(x) - F_curr(x)|
        """
        try:
            # Perform KS test
            ks_stat, p_value = stats.ks_2samp(reference_col, current_col)
            
            return float(ks_stat)
            
        except Exception as e:
            logger.error(f"Error calculating KS statistic: {e}")
            return 0.0
    
    def analyze_numerical_drift(self, reference_data: pd.DataFrame, current_data: pd.DataFrame) -> Dict[str, Any]:
        """Analyze drift in numerical features"""
        try:
            drift_results = {}
            numerical_columns = reference_data.select_dtypes(include=[np.number]).columns
            
            for col in numerical_columns:
                if col not in current_data.columns:
                    logger.warning(f"Column {col} not in current data, skipping")
                    continue
                
                ref_col = reference_data[col].dropna()
                curr_col = current_data[col].dropna()
                
                # Calculate PSI and KS
                psi_value = self.calculate_psi(ref_col, curr_col)
                ks_value = self.calculate_ks_statistic(ref_col, curr_col)
                
                # Determine drift level
                psi_level = self._interpret_psi(psi_value)
                ks_level = self._interpret_ks(ks_value)
                
                drift_results[col] = {
                    'psi_score': psi_value,
                    'psi_level': psi_level,
                    'ks_statistic': ks_value,
                    'ks_level': ks_level,
                    'reference_stats': {
                        'mean': float(ref_col.mean()),
                        'std': float(ref_col.std()),
                        'min': float(ref_col.min()),
                        'max': float(ref_col.max()),
                        'count': len(ref_col)
                    },
                    'current_stats': {
                        'mean': float(curr_col.mean()),
                        'std': float(curr_col.std()),
                        'min': float(curr_col.min()),
                        'max': float(curr_col.max()),
                        'count': len(curr_col)
                    },
                    'drift_detected': psi_level in ['moderate', 'high'] or ks_level in ['moderate', 'high']
                }
            
            return drift_results
            
        except Exception as e:
            logger.error(f"Error analyzing numerical drift: {e}")
            return {}
    
    def analyze_categorical_drift(self, reference_data: pd.DataFrame, current_data: pd.DataFrame) -> Dict[str, Any]:
        """Analyze drift in categorical features"""
        try:
            drift_results = {}
            categorical_columns = reference_data.select_dtypes(include=['object', 'category']).columns
            
            for col in categorical_columns:
                if col not in current_data.columns:
                    logger.warning(f"Column {col} not in current data, skipping")
                    continue
                
                ref_col = reference_data[col].fillna('missing')
                curr_col = current_data[col].fillna('missing')
                
                # Calculate frequency distributions
                ref_counts = ref_col.value_counts(normalize=True)
                curr_counts = curr_col.value_counts(normalize=True)
                
                # Calculate PSI for categorical data
                psi_value = self._calculate_categorical_psi(ref_counts, curr_counts)
                psi_level = self._interpret_psi(psi_value)
                
                # Get value differences
                ref_values = set(ref_counts.index)
                curr_values = set(curr_counts.index)
                
                missing_in_curr = ref_values - curr_values
                missing_in_ref = curr_values - ref_values
                
                drift_results[col] = {
                    'psi_score': psi_value,
                    'psi_level': psi_level,
                    'reference_distribution': ref_counts.to_dict(),
                    'current_distribution': curr_counts.to_dict(),
                    'missing_in_current': list(missing_in_curr),
                    'missing_in_reference': list(missing_in_ref),
                    'drift_detected': psi_level in ['moderate', 'high'],
                    'unique_values_ref': len(ref_values),
                    'unique_values_curr': len(curr_values)
                }
            
            return drift_results
            
        except Exception as e:
            logger.error(f"Error analyzing categorical drift: {e}")
            return {}
    
    def _calculate_categorical_psi(self, ref_counts: pd.Series, curr_counts: pd.Series) -> float:
        """Calculate PSI for categorical variables"""
        try:
            # Get all unique categories
            all_categories = set(ref_counts.index).union(set(curr_counts.index))
            
            # Create aligned series
            ref_aligned = pd.Series(0, index=all_categories)
            curr_aligned = pd.Series(0, index=all_categories)
            
            # Fill with actual counts
            for cat, count in ref_counts.items():
                ref_aligned[cat] = count
            
            for cat, count in curr_counts.items():
                curr_aligned[cat] = count
            
            # Normalize to proportions
            ref_prop = ref_aligned / ref_aligned.sum()
            curr_prop = curr_aligned / curr_aligned.sum()
            
            # Add small constant to avoid division by zero
            ref_prop = ref_prop.replace(0, 0.0001)
            curr_prop = curr_prop.replace(0, 0.0001)
            
            # Calculate PSI
            psi = ((curr_prop - ref_prop) * np.log(curr_prop / ref_prop)).sum()
            
            return float(psi)
            
        except Exception as e:
            logger.error(f"Error calculating categorical PSI: {e}")
            return 0.0
    
    def _interpret_psi(self, psi_value: float) -> str:
        """Interpret PSI score"""
        if psi_value < 0.1:
            return 'low'
        elif psi_value < 0.25:
            return 'moderate'
        else:
            return 'high'
    
    def _interpret_ks(self, ks_value: float) -> str:
        """Interpret KS statistic"""
        if ks_value < 0.1:
            return 'low'
        elif ks_value < 0.2:
            return 'moderate'
        else:
            return 'high'
    
    def detect_prediction_drift(self, reference_predictions: np.ndarray, current_predictions: np.ndarray) -> Dict[str, Any]:
        """Detect drift in model predictions"""
        try:
            # Calculate prediction distributions
            ref_unique, ref_counts = np.unique(reference_predictions, return_counts=True)
            curr_unique, curr_counts = np.unique(current_predictions, return_counts=True)
            
            # Calculate JS divergence
            total_ref = len(reference_predictions)
            total_curr = len(current_predictions)
            
            js_divergence = 0.0
            all_predictions = set(ref_unique).union(set(curr_unique))
            
            for pred in all_predictions:
                p_ref = np.sum(ref_counts[ref_unique == pred]) / total_ref
                p_curr = np.sum(curr_counts[curr_unique == pred]) / total_curr
                
                if p_ref > 0 and p_curr > 0:
                    js_divergence += 0.5 * (p_ref - p_curr) * np.log((p_ref + p_curr) / 2)
            
            drift_detected = js_divergence > 0.15  # Threshold for JS divergence
            drift_level = self._interpret_js_divergence(js_divergence)
            
            return {
                'js_divergence': js_divergence,
                'drift_level': drift_level,
                'drift_detected': drift_detected,
                'reference_prediction_distribution': dict(zip(ref_unique, ref_counts / total_ref)),
                'current_prediction_distribution': dict(zip(curr_unique, curr_counts / total_curr)),
                'reference_total': total_ref,
                'current_total': total_curr
            }
            
        except Exception as e:
            logger.error(f"Error detecting prediction drift: {e}")
            return {}
    
    def _interpret_js_divergence(self, js_value: float) -> str:
        """Interpret Jensen-Shannon divergence"""
        if js_value < 0.1:
            return 'low'
        elif js_value < 0.3:
            return 'moderate'
        else:
            return 'high'
    
    def generate_evidently_report(self, reference_data: pd.DataFrame, current_data: pd.DataFrame, 
                              target_column: Optional[str] = None) -> Dict[str, Any]:
        """Generate comprehensive Evidently drift report"""
        try:
            # Create data drift report
            data_drift_report = Report(metrics=[DataDriftPreset()])
            
            if target_column and target_column in reference_data.columns and target_column in current_data.columns:
                # Add target drift analysis if target column available
                target_drift_report = Report(metrics=[TargetDriftPreset()])
                
                target_results = target_drift_report.calculate(
                    reference_data=reference_data,
                    current_data=current_data,
                    column_mapping=target_column
                )
                
                drift_results = {
                    'data_drift': data_drift_report.calculate(
                        reference_data=reference_data,
                        current_data=current_data
                    ),
                    'target_drift': target_results
                }
            else:
                drift_results = {
                    'data_drift': data_drift_report.calculate(
                        reference_data=reference_data,
                        current_data=current_data
                    ),
                    'target_drift': None
                }
            
            # Extract key metrics
            overall_drift_score = 0.0
            drift_summary = {}
            
            if 'data_drift' in drift_results:
                data_drift = drift_results['data_drift']
                
                # Calculate overall drift score
                if hasattr(data_drift, 'metrics'):
                    drift_metrics = data_drift.metrics
                    for metric in drift_metrics:
                        if hasattr(metric, 'value'):
                            overall_drift_score += float(metric.value)
                
                # Extract drift summary
                drift_summary = {
                    'dataset_drift': float(data_drift.metrics[0].value) if len(data_drift.metrics) > 0 else 0,
                    'drift_share': float(data_drift.metrics[1].value) if len(data_drift.metrics) > 1 else 0
                }
            
            return {
                'evidently_report': drift_results,
                'overall_drift_score': overall_drift_score,
                'drift_summary': drift_summary,
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error generating Evidently report: {e}")
            return {'error': str(e)}
    
    def run_comprehensive_drift_analysis(self, target_column: Optional[str] = None) -> Dict[str, Any]:
        """Run complete drift analysis"""
        try:
            logger.info("Starting comprehensive drift analysis")
            
            # Load data
            reference_data, current_data = self.load_data()
            
            # Analyze numerical drift
            numerical_drift = self.analyze_numerical_drift(reference_data, current_data)
            
            # Analyze categorical drift
            categorical_drift = self.analyze_categorical_drift(reference_data, current_data)
            
            # Generate Evidently report
            evidently_results = self.generate_evidently_report(reference_data, current_data, target_column)
            
            # Combine all results
            total_drift_detected = False
            total_features_analyzed = 0
            drifting_features = []
            
            # Check numerical drift
            for col, results in numerical_drift.items():
                total_features_analyzed += 1
                if results.get('drift_detected', False):
                    total_drift_detected = True
                    drifting_features.append(f"{col} (numerical)")
            
            # Check categorical drift
            for col, results in categorical_drift.items():
                total_features_analyzed += 1
                if results.get('drift_detected', False):
                    total_drift_detected = True
                    drifting_features.append(f"{col} (categorical)")
            
            # Calculate overall drift metrics
            drift_percentage = (len(drifting_features) / total_features_analyzed * 100) if total_features_analyzed > 0 else 0
            
            analysis_results = {
                'drift_detected': total_drift_detected,
                'drift_percentage': drift_percentage,
                'drifting_features': drifting_features,
                'total_features_analyzed': total_features_analyzed,
                'numerical_drift': numerical_drift,
                'categorical_drift': categorical_drift,
                'evidently_results': evidently_results,
                'analysis_timestamp': datetime.now().isoformat()
            }
            
            # Store results
            self.analysis_results = analysis_results
            
            logger.info(f"Drift analysis completed. Drift detected: {total_drift_detected}")
            logger.info(f"Drifting features: {len(drifting_features)}/{total_features_analyzed}")
            
            return analysis_results
            
        except Exception as e:
            logger.error(f"Error in comprehensive drift analysis: {e}")
            return {'error': str(e)}
    
    def get_drift_metrics_for_prometheus(self) -> Dict[str, float]:
        """Extract drift metrics for Prometheus monitoring"""
        try:
            if not self.analysis_results:
                return {}
            
            metrics = {}
            
            # Overall drift metrics
            metrics['model_psi_score'] = 0.0  # Average PSI across all features
            metrics['model_ks_statistic'] = 0.0  # Average KS across all features
            metrics['model_prediction_drift'] = 0.0  # Overall prediction drift
            metrics['model_drift_detected'] = 1.0 if self.analysis_results.get('drift_detected', False) else 0.0
            metrics['model_drift_percentage'] = self.analysis_results.get('drift_percentage', 0.0)
            
            # Calculate average PSI and KS
            numerical_drift = self.analysis_results.get('numerical_drift', {})
            total_psi = 0
            total_ks = 0
            psi_count = 0
            
            for col, results in numerical_drift.items():
                total_psi += results.get('psi_score', 0)
                total_ks += results.get('ks_statistic', 0)
                psi_count += 1
            
            if psi_count > 0:
                metrics['model_psi_score'] = total_psi / psi_count
                metrics['model_ks_statistic'] = total_ks / psi_count
            
            # Extract Evidently metrics
            evidently_results = self.analysis_results.get('evidently_results', {})
            drift_summary = evidently_results.get('drift_summary', {})
            
            if 'dataset_drift' in drift_summary:
                metrics['model_dataset_drift'] = drift_summary['dataset_drift']
            if 'drift_share' in drift_summary:
                metrics['model_drift_share'] = drift_summary['drift_share']
            
            logger.info(f"Generated drift metrics for Prometheus: {len(metrics)} metrics")
            return metrics
            
        except Exception as e:
            logger.error(f"Error generating drift metrics: {e}")
            return {}


# Drift analysis function for Airflow DAGs
def run_drift_analysis(
    reference_data_path: str,
    current_data_path: str,
    target_column: Optional[str] = None
) -> Dict[str, Any]:
    """
    Run drift analysis for Airflow integration
    """
    try:
        detector = EvidentlyDriftDetector(reference_data_path, current_data_path)
        results = detector.run_comprehensive_drift_analysis(target_column)
        
        # Save results to file for monitoring
        results_path = "/tmp/drift_analysis_results.json"
        with open(results_path, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        logger.info(f"Drift analysis results saved to: {results_path}")
        
        # Generate Prometheus metrics
        drift_metrics = detector.get_drift_metrics_for_prometheus()
        
        # Push metrics to Prometheus (in production, would use Prometheus client)
        logger.info(f"Drift metrics for Prometheus: {drift_metrics}")
        
        return results
        
    except Exception as e:
        logger.error(f"Error in drift analysis: {e}")
        return {'error': str(e)}


# Function to create Evidently dashboard (for development/debugging)
def create_drift_dashboard(
    reference_data_path: str,
    current_data_path: str,
    output_path: str = "/tmp/dift_dashboard.html"
):
    """Create HTML dashboard for drift visualization"""
    try:
        detector = EvidentlyDriftDetector(reference_data_path, current_data_path)
        
        # Load data
        reference_data, current_data = detector.load_data()
        
        # Create Evidently dashboard
        dashboard = Dashboard(tabs=[DataDriftPreset()])
        dashboard.calculate(reference_data, current_data)
        
        # Save dashboard
        dashboard.save(output_path)
        
        logger.info(f"Drift dashboard saved to: {output_path}")
        return output_path
        
    except Exception as e:
        logger.error(f"Error creating drift dashboard: {e}")
        return None


if __name__ == "__main__":
    # Example usage
    reference_path = "/tmp/reference_data.csv"
    current_path = "/tmp/current_data.csv"
    
    # Create sample data for testing
    import pandas as pd
    import numpy as np
    
    # Generate reference data
    np.random.seed(42)
    n_ref = 1000
    reference_data = pd.DataFrame({
        'patient_id': range(n_ref),
        'age': np.random.normal(50, 15, n_ref),
        'gender': np.random.choice(['M', 'F'], n_ref),
        'clinical_score': np.random.normal(0.6, 0.2, n_ref),
        'outcome': np.random.choice([0, 1], n_ref, p=[0.3, 0.7])
    })
    
    # Generate current data with some drift
    np.random.seed(24)
    n_curr = 1000
    current_data = pd.DataFrame({
        'patient_id': range(n_curr),
        'age': np.random.normal(55, 15, n_curr),  # Shifted age
        'gender': np.random.choice(['M', 'F'], n_curr),
        'clinical_score': np.random.normal(0.7, 0.2, n_curr),  # Shifted score
        'outcome': np.random.choice([0, 1], n_curr, p=[0.4, 0.6])  # Different outcome distribution
    })
    
    # Save sample data
    reference_data.to_csv(reference_path, index=False)
    current_data.to_csv(current_path, index=False)
    
    # Run drift analysis
    results = run_drift_analysis(reference_path, current_path, target_column='outcome')
    
    print("Drift Analysis Results:")
    print(json.dumps(results, indent=2, default=str))
    
    # Create dashboard
    dashboard_path = create_drift_dashboard(reference_path, current_path)
    print(f"Dashboard created: {dashboard_path}")