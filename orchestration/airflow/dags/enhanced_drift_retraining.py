"""
Enhanced Drift-Triggered Retraining DAG
Advanced drift detection with feature-level analysis and multi-model retraining strategies
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.operators.trigger_dagrun import TriggerDagRunOperator
import requests
import json
import logging
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional

# Configuration
DEFAULT_ARGS = {
    'owner': 'mlops-team',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1),
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
    'catchup': False,
}

# Monitoring endpoints
PROMETHEUS_URL = "http://prometheus-service.monitoring.svc.cluster.local:9090"
MLFLOW_TRACKING_URI = "http://mlflow:5000"
EVIDENTLY_SERVICE_URL = "http://evidently-service:8080"

# Advanced thresholds
FEATURE_DRIFT_THRESHOLDS = {
    'age': {'psi': 0.15, 'ks': 0.10},
    'gender': {'psi': 0.20, 'ks': 0.15},
    'blood_pressure': {'psi': 0.12, 'ks': 0.08},
    'heart_rate': {'psi': 0.12, 'ks': 0.08},
    'temperature': {'psi': 0.10, 'ks': 0.06},
    'lab_result_1': {'psi': 0.15, 'ks': 0.10},
    'lab_result_2': {'psi': 0.15, 'ks': 0.10},
}

MODEL_SPECIFIC_THRESHOLDS = {
    'clinical_risk_model': {
        'performance': {'min_accuracy': 0.80, 'min_recall': 0.75},
        'drift': {'max_psi': 0.25, 'max_ks': 0.15}
    },
    'adverse_event_predictor': {
        'performance': {'min_accuracy': 0.75, 'min_recall': 0.80},
        'drift': {'max_psi': 0.30, 'max_ks': 0.20}
    }
}


def check_feature_level_drift(**context) -> Dict[str, Any]:
    """Perform feature-level drift analysis using EvidentlyAI"""
    try:
        # Get current data sample for drift analysis
        current_data = get_current_data_sample()
        
        # Call EvidentlyAI service for detailed drift analysis
        drift_payload = {
            "current_data": current_data,
            "reference_data_path": "s3://clinical-features/reference/baseline.parquet",
            "feature_thresholds": FEATURE_DRIFT_THRESHOLDS
        }
        
        response = requests.post(
            f"{EVIDENTLY_SERVICE_URL}/api/drift/feature-level",
            json=drift_payload,
            timeout=60
        )
        
        if response.status_code == 200:
            drift_results = response.json()
            
            # Analyze feature-level drift
            drifted_features = []
            for feature, metrics in drift_results.get('feature_metrics', {}).items():
                thresholds = FEATURE_DRIFT_THRESHOLDS.get(feature, {'psi': 0.15, 'ks': 0.10})
                
                psi_drift = metrics.get('psi_score', 0) > thresholds['psi']
                ks_drift = metrics.get('ks_statistic', 0) > thresholds['ks']
                
                if psi_drift or ks_drift:
                    drifted_features.append({
                        'feature': feature,
                        'psi_score': metrics.get('psi_score', 0),
                        'ks_statistic': metrics.get('ks_statistic', 0),
                        'psi_threshold': thresholds['psi'],
                        'ks_threshold': thresholds['ks'],
                        'drift_type': 'both' if psi_drift and ks_drift else 'psi' if psi_drift else 'ks'
                    })
            
            result = {
                'feature_drift_checked': True,
                'drifted_features': drifted_features,
                'total_features_analyzed': len(drift_results.get('feature_metrics', {})),
                'drift_summary': drift_results.get('summary', {}),
                'needs_retraining': len(drifted_features) >= 3,  # Retrain if 3+ features drifted
                'timestamp': datetime.now().isoformat()
            }
            
            logging.info(f"Feature-level drift analysis: {len(drifted_features)} features drifted")
            return result
            
        else:
            logging.error(f"EvidentlyAI service error: {response.status_code}")
            return {'feature_drift_checked': False, 'error': 'Service unavailable'}
            
    except Exception as e:
        logging.error(f"Error in feature-level drift analysis: {e}")
        return {'feature_drift_checked': False, 'error': str(e)}


def get_current_data_sample() -> List[Dict]:
    """Get current data sample for drift analysis"""
    # This would typically query recent data from your data store
    # For now, return mock data structure
    return [
        {
            'age': np.random.randint(18, 80),
            'gender': np.random.choice([0, 1]),
            'blood_pressure': np.random.normal(120, 15),
            'heart_rate': np.random.normal(72, 10),
            'temperature': np.random.normal(98.6, 0.5),
            'lab_result_1': np.random.normal(100, 20),
            'lab_result_2': np.random.normal(50, 10)
        }
        for _ in range(100)
    ]


def check_model_specific_performance(**context) -> Dict[str, Any]:
    """Check performance for specific models with custom thresholds"""
    try:
        model_performance = {}
        
        for model_name, thresholds in MODEL_SPECIFIC_THRESHOLDS.items():
            # Query Prometheus for model-specific metrics
            accuracy_query = f'avg(model_accuracy{{model="{model_name}"}})'
            recall_query = f'avg(model_recall{{model="{model_name}"}})'
            
            accuracy_response = requests.get(
                f"{PROMETHEUS_URL}/api/v1/query",
                params={'query': accuracy_query},
                timeout=30
            )
            
            recall_response = requests.get(
                f"{PROMETHEUS_URL}/api/v1/query",
                params={'query': recall_query},
                timeout=30
            )
            
            current_accuracy = extract_prometheus_value(accuracy_response)
            current_recall = extract_prometheus_value(recall_response)
            
            performance_issues = []
            
            if current_accuracy and current_accuracy < thresholds['performance']['min_accuracy']:
                performance_issues.append({
                    'metric': 'accuracy',
                    'current': current_accuracy,
                    'threshold': thresholds['performance']['min_accuracy'],
                    'severity': 'high'
                })
            
            if current_recall and current_recall < thresholds['performance']['min_recall']:
                performance_issues.append({
                    'metric': 'recall',
                    'current': current_recall,
                    'threshold': thresholds['performance']['min_recall'],
                    'severity': 'high'
                })
            
            model_performance[model_name] = {
                'current_accuracy': current_accuracy,
                'current_recall': current_recall,
                'performance_issues': performance_issues,
                'needs_retraining': len(performance_issues) > 0
            }
        
        result = {
            'model_performance_checked': True,
            'model_performance': model_performance,
            'any_model_needs_retraining': any(
                perf.get('needs_retraining', False) 
                for perf in model_performance.values()
            ),
            'timestamp': datetime.now().isoformat()
        }
        
        logging.info(f"Model-specific performance check: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error in model-specific performance check: {e}")
        return {'model_performance_checked': False, 'error': str(e)}


def extract_prometheus_value(response) -> Optional[float]:
    """Extract value from Prometheus response"""
    if response.status_code == 200:
        data = response.json()
        if data.get('data', {}).get('result'):
            return float(data['data']['result'][0]['value'][1])
    return None


def analyze_retraining_strategy(**context) -> Dict[str, Any]:
    """Determine optimal retraining strategy based on drift patterns"""
    try:
        ti = context['ti']
        feature_drift_result = ti.xcom_pull(task_ids='check_feature_level_drift')
        model_performance_result = ti.xcom_pull(task_ids='check_model_specific_performance')
        
        drifted_features = feature_drift_result.get('drifted_features', [])
        model_performance = model_performance_result.get('model_performance', {})
        
        # Analyze drift patterns
        drift_patterns = analyze_drift_patterns(drifted_features)
        
        # Determine retraining strategy
        strategy = determine_retraining_strategy(drift_patterns, model_performance)
        
        result = {
            'strategy_analysis_completed': True,
            'drift_patterns': drift_patterns,
            'retraining_strategy': strategy,
            'recommended_models': strategy.get('models_to_retrain', []),
            'priority': strategy.get('priority', 'medium'),
            'timestamp': datetime.now().isoformat()
        }
        
        logging.info(f"Retraining strategy analysis: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error in retraining strategy analysis: {e}")
        return {'strategy_analysis_completed': False, 'error': str(e)}


def analyze_drift_patterns(drifted_features: List[Dict]) -> Dict[str, Any]:
    """Analyze patterns in drifted features"""
    patterns = {
        'critical_features_drifted': 0,
        'clinical_features_drifted': 0,
        'lab_features_drifted': 0,
        'demographic_features_drifted': 0,
        'high_severity_drift': False
    }
    
    critical_features = {'blood_pressure', 'heart_rate', 'temperature'}
    clinical_features = {'blood_pressure', 'heart_rate', 'temperature', 'lab_result_1', 'lab_result_2'}
    lab_features = {'lab_result_1', 'lab_result_2'}
    demographic_features = {'age', 'gender'}
    
    for feature in drifted_features:
        feature_name = feature['feature']
        
        if feature_name in critical_features:
            patterns['critical_features_drifted'] += 1
        if feature_name in clinical_features:
            patterns['clinical_features_drifted'] += 1
        if feature_name in lab_features:
            patterns['lab_features_drifted'] += 1
        if feature_name in demographic_features:
            patterns['demographic_features_drifted'] += 1
        
        # Check for high severity drift
        if (feature.get('psi_score', 0) > 0.3 or 
            feature.get('ks_statistic', 0) > 0.2):
            patterns['high_severity_drift'] = True
    
    return patterns


def determine_retraining_strategy(drift_patterns: Dict, model_performance: Dict) -> Dict[str, Any]:
    """Determine optimal retraining strategy"""
    strategy = {
        'models_to_retrain': [],
        'priority': 'medium',
        'data_sampling_strategy': 'full',
        'feature_engineering_needed': False,
        'hyperparameter_tuning': 'standard'
    }
    
    # Check if critical features drifted
    if drift_patterns['critical_features_drifted'] >= 2:
        strategy['priority'] = 'high'
        strategy['models_to_retrain'] = ['clinical_risk_model', 'adverse_event_predictor']
        strategy['feature_engineering_needed'] = True
    
    # Check if lab features drifted significantly
    elif drift_patterns['lab_features_drifted'] >= 1:
        strategy['priority'] = 'medium'
        strategy['models_to_retrain'] = ['adverse_event_predictor']
    
    # Check model-specific performance issues
    for model_name, perf in model_performance.items():
        if perf.get('needs_retraining', False):
            if model_name not in strategy['models_to_retrain']:
                strategy['models_to_retrain'].append(model_name)
            
            # Upgrade priority if any model has performance issues
            if strategy['priority'] != 'high':
                strategy['priority'] = 'medium'
    
    # If no specific patterns but general drift, retrain all models
    if not strategy['models_to_retrain'] and drift_patterns['clinical_features_drifted'] >= 3:
        strategy['models_to_retrain'] = ['clinical_risk_model', 'adverse_event_predictor']
        strategy['priority'] = 'medium'
    
    return strategy


def trigger_targeted_retraining(**context) -> Dict[str, Any]:
    """Trigger targeted retraining based on strategy analysis"""
    try:
        ti = context['ti']
        strategy_result = ti.xcom_pull(task_ids='analyze_retraining_strategy')
        
        strategy = strategy_result.get('retraining_strategy', {})
        models_to_retrain = strategy.get('models_to_retrain', [])
        
        if not models_to_retrain:
            return {
                'targeted_retraining_triggered': False,
                'reason': 'No models need retraining based on strategy analysis',
                'timestamp': datetime.now().isoformat()
            }
        
        # Prepare trigger parameters for integrated MLOps pipeline
        trigger_payload = {
            'models_to_retrain': models_to_retrain,
            'retraining_strategy': strategy,
            'priority': strategy.get('priority', 'medium'),
            'trigger_timestamp': datetime.utcnow().isoformat(),
            'feature_engineering_needed': strategy.get('feature_engineering_needed', False),
            'hyperparameter_tuning': strategy.get('hyperparameter_tuning', 'standard'),
            'trigger_source': 'enhanced_drift_detection',
            'drift_patterns': strategy_result.get('drift_patterns', {}),
            'drift_severity': 'high' if strategy.get('priority') == 'high' else 'medium'
        }
        
        result = {
            'targeted_retraining_triggered': True,
            'models_to_retrain': models_to_retrain,
            'trigger_payload': trigger_payload,
            'strategy_summary': strategy,
            'timestamp': datetime.now().isoformat()
        }
        
        logging.info(f"Targeted retraining triggered: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error triggering targeted retraining: {e}")
        return {'targeted_retraining_triggered': False, 'error': str(e)}


def validate_drift_analysis_results(**context) -> Dict[str, Any]:
    """Validate drift analysis results and ensure data quality"""
    try:
        ti = context['ti']
        feature_drift_result = ti.xcom_pull(task_ids='check_feature_level_drift')
        model_performance_result = ti.xcom_pull(task_ids='check_model_specific_performance')
        
        # Validate feature drift analysis
        if not feature_drift_result.get('feature_drift_checked', False):
            return {
                'validation_passed': False,
                'reason': 'Feature drift analysis failed',
                'timestamp': datetime.now().isoformat()
            }
        
        # Validate model performance check
        if not model_performance_result.get('model_performance_checked', False):
            return {
                'validation_passed': False,
                'reason': 'Model performance check failed',
                'timestamp': datetime.now().isoformat()
            }
        
        # Check data quality metrics
        drifted_features = feature_drift_result.get('drifted_features', [])
        total_features = feature_drift_result.get('total_features_analyzed', 0)
        
        if total_features == 0:
            return {
                'validation_passed': False,
                'reason': 'No features analyzed - possible data quality issue',
                'timestamp': datetime.now().isoformat()
            }
        
        # Calculate drift ratio
        drift_ratio = len(drifted_features) / total_features if total_features > 0 else 0
        
        validation_result = {
            'validation_passed': True,
            'drift_ratio': drift_ratio,
            'total_features_analyzed': total_features,
            'drifted_features_count': len(drifted_features),
            'data_quality_ok': True,
            'timestamp': datetime.now().isoformat()
        }
        
        logging.info(f"Drift analysis validation: {validation_result}")
        return validation_result
        
    except Exception as e:
        logging.error(f"Error validating drift analysis: {e}")
        return {'validation_passed': False, 'error': str(e)}


# Create enhanced DAG
with DAG(
    dag_id='enhanced_drift_retraining',
    default_args=DEFAULT_ARGS,
    schedule_interval=timedelta(hours=1),  # Check every hour
    description='Advanced drift detection with feature-level analysis and targeted retraining',
    catchup=False,
    tags=['mlops', 'monitoring', 'drift-detection', 'retraining', 'enhanced'],
    max_active_runs=1,
) as dag:
    
    # Start enhanced monitoring
    start_enhanced_monitoring = BashOperator(
        task_id='start_enhanced_monitoring',
        bash_command='echo "Starting enhanced drift monitoring with feature-level analysis..."',
        dag=dag
    )
    
    # Feature-level drift analysis
    feature_drift_analysis = PythonOperator(
        task_id='check_feature_level_drift',
        python_callable=check_feature_level_drift,
        dag=dag
    )
    
    # Model-specific performance check
    model_performance_check = PythonOperator(
        task_id='check_model_specific_performance',
        python_callable=check_model_specific_performance,
        dag=dag
    )
    
    # Strategy analysis
    strategy_analysis = PythonOperator(
        task_id='analyze_retraining_strategy',
        python_callable=analyze_retraining_strategy,
        dag=dag
    )
    
    # Trigger targeted retraining
    trigger_targeted = PythonOperator(
        task_id='trigger_targeted_retraining',
        python_callable=trigger_targeted_retraining,
        dag=dag
    )
    
    # Launch retraining pipelines for each model
    launch_retraining_pipelines = TriggerDagRunOperator(
        task_id='launch_retraining_pipelines',
        trigger_dag_id='integrated_mlops_pipeline',
        conf="""{{ ti.xcom_pull(task_ids='trigger_targeted_retraining') | tojson }}""",
        reset_dag_run=False,
        wait_for_completion=False,
        dag=dag,
    )
    
    # Define task dependencies
    start_enhanced_monitoring >> [feature_drift_analysis, model_performance_check]
    [feature_drift_analysis, model_performance_check] >> strategy_analysis
    strategy_analysis >> trigger_targeted
    trigger_targeted >> launch_retraining_pipelines