"""
Drift-Triggered Retraining DAG
Automatically triggers retraining when model performance degrades or data drift is detected
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.operators.trigger_dagrun import TriggerDagRunOperator
from airflow.providers.slack.operators.slack import SlackAPIPostOperator
from airflow.sensors.http import HttpSensor
import requests
import json
import logging
from typing import Dict, Any, List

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
ALERTMANAGER_URL = "http://alertmanager-service.monitoring.svc.cluster.local:9093"

# Thresholds
PERFORMANCE_THRESHOLDS = {
    'min_accuracy': 0.75,
    'max_error_rate': 0.05,
    'max_latency_p99': 2.0,  # seconds
    'min_throughput': 10  # requests per second
}

DRIFT_THRESHOLDS = {
    'max_psi_score': 0.25,  # Population Stability Index
    'max_ks_statistic': 0.15,  # Kolmogorov-Smirnov
    'max_prediction_drift': 0.2,
    'min_confidence_score': 0.8
}


def check_model_performance(**context) -> Dict[str, Any]:
    """Check current model performance against thresholds"""
    try:
        # Query Prometheus for performance metrics
        performance_queries = {
            'accuracy': 'avg(model_accuracy_metric)',
            'error_rate': 'sum(rate(istio_requests_total{destination_service=~".*model.*",response_code=~"5.."}[5m])) / sum(rate(istio_requests_total{destination_service=~".*model.*"}[5m]))',
            'latency_p99': 'histogram_quantile(0.99, sum(rate(istio_request_duration_seconds_bucket{destination_service=~".*model.*"}[5m])))',
            'throughput': 'sum(rate(istio_requests_total{destination_service=~".*model.*",response_code!~"5.."}[5m]))'
        }
        
        current_metrics = {}
        
        for metric_name, query in performance_queries.items():
            response = requests.get(
                f"{PROMETHEUS_URL}/api/v1/query",
                params={'query': query, 'time': datetime.now().timestamp()},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('data', {}).get('result'):
                    value = data['data']['result'][0]['value'][1]
                    current_metrics[metric_name] = float(value)
                else:
                    current_metrics[metric_name] = 0.0
            else:
                logging.error(f"Failed to query {metric_name}: {response.status_code}")
                current_metrics[metric_name] = None
        
        # Check performance against thresholds
        performance_issues = []
        
        if current_metrics.get('accuracy') is not None and \
           current_metrics['accuracy'] < PERFORMANCE_THRESHOLDS['min_accuracy']:
            performance_issues.append({
                'metric': 'accuracy',
                'current': current_metrics['accuracy'],
                'threshold': PERFORMANCE_THRESHOLDS['min_accuracy'],
                'severity': 'high'
            })
        
        if current_metrics.get('error_rate') is not None and \
           current_metrics['error_rate'] > PERFORMANCE_THRESHOLDS['max_error_rate']:
            performance_issues.append({
                'metric': 'error_rate',
                'current': current_metrics['error_rate'],
                'threshold': PERFORMANCE_THRESHOLDS['max_error_rate'],
                'severity': 'high'
            })
        
        if current_metrics.get('latency_p99') is not None and \
           current_metrics['latency_p99'] > PERFORMANCE_THRESHOLDS['max_latency_p99']:
            performance_issues.append({
                'metric': 'latency_p99',
                'current': current_metrics['latency_p99'],
                'threshold': PERFORMANCE_THRESHOLDS['max_latency_p99'],
                'severity': 'medium'
            })
        
        if current_metrics.get('throughput') is not None and \
           current_metrics['throughput'] < PERFORMANCE_THRESHOLDS['min_throughput']:
            performance_issues.append({
                'metric': 'throughput',
                'current': current_metrics['throughput'],
                'threshold': PERFORMANCE_THRESHOLDS['min_throughput'],
                'severity': 'medium'
            })
        
        result = {
            'performance_checked': True,
            'current_metrics': current_metrics,
            'performance_issues': performance_issues,
            'needs_retraining': len(performance_issues) > 0,
            'timestamp': datetime.now().isoformat()
        }
        
        logging.info(f"Performance check result: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error checking model performance: {e}")
        return {'performance_checked': False, 'error': str(e)}


def check_data_drift(**context) -> Dict[str, Any]:
    """Check for data and concept drift"""
    try:
        # Query drift metrics from Prometheus or monitoring system
        drift_queries = {
            'psi_score': 'avg(model_psi_score)',
            'ks_statistic': 'avg(model_ks_statistic)',
            'prediction_drift': 'avg(model_prediction_drift_score)',
            'confidence_score': 'avg(model_confidence_score)'
        }
        
        current_drift_metrics = {}
        
        for metric_name, query in drift_queries.items():
            response = requests.get(
                f"{PROMETHEUS_URL}/api/v1/query",
                params={'query': query, 'time': datetime.now().timestamp()},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('data', {}).get('result'):
                    value = data['data']['result'][0]['value'][1]
                    current_drift_metrics[metric_name] = float(value)
                else:
                    current_drift_metrics[metric_name] = 0.0
            else:
                logging.error(f"Failed to query drift {metric_name}: {response.status_code}")
                current_drift_metrics[metric_name] = None
        
        # Check drift against thresholds
        drift_issues = []
        
        if current_drift_metrics.get('psi_score') is not None and \
           current_drift_metrics['psi_score'] > DRIFT_THRESHOLDS['max_psi_score']:
            drift_issues.append({
                'metric': 'psi_score',
                'current': current_drift_metrics['psi_score'],
                'threshold': DRIFT_THRESHOLDS['max_psi_score'],
                'severity': 'high'
            })
        
        if current_drift_metrics.get('ks_statistic') is not None and \
           current_drift_metrics['ks_statistic'] > DRIFT_THRESHOLDS['max_ks_statistic']:
            drift_issues.append({
                'metric': 'ks_statistic',
                'current': current_drift_metrics['ks_statistic'],
                'threshold': DRIFT_THRESHOLDS['max_ks_statistic'],
                'severity': 'high'
            })
        
        if current_drift_metrics.get('prediction_drift') is not None and \
           current_drift_metrics['prediction_drift'] > DRIFT_THRESHOLDS['max_prediction_drift']:
            drift_issues.append({
                'metric': 'prediction_drift',
                'current': current_drift_metrics['prediction_drift'],
                'threshold': DRIFT_THRESHOLDS['max_prediction_drift'],
                'severity': 'medium'
            })
        
        if current_drift_metrics.get('confidence_score') is not None and \
           current_drift_metrics['confidence_score'] < DRIFT_THRESHOLDS['min_confidence_score']:
            drift_issues.append({
                'metric': 'confidence_score',
                'current': current_drift_metrics['confidence_score'],
                'threshold': DRIFT_THRESHOLDS['min_confidence_score'],
                'severity': 'medium'
            })
        
        result = {
            'drift_checked': True,
            'current_drift_metrics': current_drift_metrics,
            'drift_issues': drift_issues,
            'needs_retraining': len(drift_issues) > 0,
            'timestamp': datetime.now().isoformat()
        }
        
        logging.info(f"Drift check result: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error checking data drift: {e}")
        return {'drift_checked': False, 'error': str(e)}


def evaluate_retraining_need(**context) -> Dict[str, Any]:
    """Evaluate if retraining is needed based on performance and drift"""
    try:
        ti = context['ti']
        performance_result = ti.xcom_pull(task_ids='check_model_performance')
        drift_result = ti.xcom_pull(task_ids='check_data_drift')
        
        needs_retraining = False
        retraining_reasons = []
        priority = 'low'
        
        # Check performance degradation
        if performance_result.get('needs_retraining'):
            needs_retraining = True
            performance_issues = performance_result.get('performance_issues', [])
            
            for issue in performance_issues:
                retraining_reasons.append({
                    'type': 'performance_degradation',
                    'metric': issue['metric'],
                    'current': issue['current'],
                    'threshold': issue['threshold'],
                    'severity': issue['severity']
                })
                
                if issue['severity'] == 'high':
                    priority = 'high'
        
        # Check data/concept drift
        if drift_result.get('needs_retraining'):
            needs_retraining = True
            drift_issues = drift_result.get('drift_issues', [])
            
            for issue in drift_issues:
                retraining_reasons.append({
                    'type': 'data_drift' if 'psi' in issue['metric'] or 'ks' in issue['metric'] else 'concept_drift',
                    'metric': issue['metric'],
                    'current': issue['current'],
                    'threshold': issue['threshold'],
                    'severity': issue['severity']
                })
                
                if issue['severity'] == 'high':
                    priority = 'high'
        
        # Add time-based retraining (weekly)
        days_since_last_retrain = 7  # Default to retraining needed
        try:
            # Get last successful training run from MLflow
            response = requests.get(
                f"{MLFLOW_TRACKING_URI}/api/2.0/mlflow/runs/search",
                params={'experiment_ids': 'clinical_trials_training', 'max_results': 1},
                timeout=30
            )
            
            if response.status_code == 200:
                runs = response.json().get('runs', [])
                if runs:
                    last_run = runs[0]
                    end_time = last_run.get('end_time')
                    if end_time:
                        last_training_date = datetime.fromtimestamp(end_time / 1000)
                        days_since_last_retrain = (datetime.now() - last_training_date).days
                        
                        if days_since_last_retrain >= 7:
                            needs_retraining = True
                            retraining_reasons.append({
                                'type': 'scheduled',
                                'days_since_last_training': days_since_last_retrain,
                                'severity': 'low'
                            })
        except Exception as e:
            logging.warning(f"Could not check last training date: {e}")
        
        result = {
            'evaluation_completed': True,
            'needs_retraining': needs_retraining,
            'retraining_reasons': retraining_reasons,
            'priority': priority,
            'days_since_last_training': days_since_last_retrain,
            'current_performance': performance_result.get('current_metrics', {}),
            'current_drift': drift_result.get('current_drift_metrics', {}),
            'timestamp': datetime.now().isoformat()
        }
        
        logging.info(f"Retraining evaluation: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error evaluating retraining need: {e}")
        return {'evaluation_completed': False, 'error': str(e)}


def trigger_retraining_pipeline(**context) -> Dict[str, Any]:
    """Trigger the main MLOps retraining pipeline"""
    try:
        ti = context['ti']
        evaluation_result = ti.xcom_pull(task_ids='evaluate_retraining_need')
        
        if not evaluation_result.get('needs_retraining'):
            result = {
                'retraining_triggered': False,
                'reason': 'No retraining needed',
                'timestamp': datetime.now().isoformat()
            }
            logging.info(f"No retraining triggered: {result}")
            return result
        
        # Prepare trigger parameters
        trigger_payload = {
            'trigger_reasons': evaluation_result.get('retraining_reasons'),
            'priority': evaluation_result.get('priority', 'medium'),
            'trigger_timestamp': datetime.utcnow().isoformat(),
        }

        priority = evaluation_result.get('priority', 'medium')
        retraining_reasons = evaluation_result.get('retraining_reasons', [])
        
        # Format reasons for logging/notification
        reason_text = "\n".join([
            f"- {reason['type']}: {reason.get('metric', 'scheduled')} "
            f"(Current: {reason.get('current', reason.get('days_since_last_training', 'N/A'))}, "
            f"Threshold: {reason.get('threshold', '7 days')})"
            for reason in retraining_reasons
        ])
        
        result = {
            'retraining_triggered': True,
            'priority': priority,
            'retraining_reasons': retraining_reasons,
            'reason_text': reason_text,
            'trigger_params': {'conf': trigger_payload},
            'timestamp': datetime.now().isoformat()
        }
        
        alert_payload = [
            {
                "labels": {
                    "alertname": "ClinicalModelRetrainingTriggered",
                    "severity": priority,
                },
                "annotations": {
                    "summary": "Automated retraining launched",
                    "description": reason_text or "Automated trigger without detailed reasons.",
                },
            }
        ]

        try:
            requests.post(f"{ALERTMANAGER_URL}/api/v2/alerts", json=alert_payload, timeout=10)
        except Exception as alert_exc:
            logging.warning(f"Failed to notify Alertmanager: {alert_exc}")
        
        logging.info(f"Retraining triggered: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error triggering retraining: {e}")
        return {'retraining_triggered': False, 'error': str(e)}


def should_trigger_retraining(**context) -> str:
    """Branch decision: trigger retraining or skip"""
    try:
        ti = context['ti']
        evaluation_result = ti.xcom_pull(task_ids='evaluate_retraining_need')
        
        if evaluation_result.get('needs_retraining'):
            return 'trigger_retraining'
        else:
            return 'skip_retraining'
            
    except Exception as e:
        logging.error(f"Error in retraining decision: {e}")
        return 'skip_retraining'


def send_retraining_notification(**context):
    """Send notification about retraining trigger"""
    try:
        ti = context['ti']
        trigger_result = ti.xcom_pull(task_ids='trigger_retraining_pipeline') or {}
        triggered_run_id = ti.xcom_pull(task_ids='launch_integrated_pipeline')
        priority = trigger_result.get('priority', 'medium')
        
        if priority == 'high':
            emoji = '🚨'
            channel = '#mlops-alerts'
        elif priority == 'medium':
            emoji = '⚠️'
            channel = '#mlops-warnings'
        else:
            emoji = '📋'
            channel = '#mlops-info'
        
        message = f"""
{emoji} **Automated Retraining Triggered**

**Priority:** {priority.upper()}
**Timestamp:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Triggered DAG Run:** {triggered_run_id or 'queued'}

**Reasons:**
{trigger_result.get('reason_text', 'N/A')}

**Next Steps:**
- Integrated MLOps pipeline will be triggered
- New data versioning will be performed
- Model will be retrained and evaluated
- Progressive deployment will be initiated

Monitor progress in Airflow UI and Grafana dashboards.
"""
        
        return SlackAPIPostOperator(
            task_id='send_retraining_notification',
            slack_conn_id='slack_default',
            channel=channel,
            text=message
        ).execute(context=context)
        
    except Exception as e:
        logging.error(f"Error sending retraining notification: {e}")


def send_no_retraining_notification(**context):
    """Send notification when no retraining is needed"""
    try:
        message = f"""
✅ **No Retraining Required**

**Timestamp:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Model performance is within acceptable thresholds and no significant drift detected.

System health: 🟢 Normal
Next check: 1 hour
"""
        
        return SlackAPIPostOperator(
            task_id='send_no_retraining_notification',
            slack_conn_id='slack_default',
            channel='#mlops-info',
            text=message
        ).execute(context=context)
        
    except Exception as e:
        logging.error(f"Error sending no-retraining notification: {e}")


# Create DAG
with DAG(
    dag_id='drift_triggered_retraining',
    default_args=DEFAULT_ARGS,
    schedule_interval=timedelta(minutes=30),  # Check every 30 minutes
    description='Automated retraining triggered by performance degradation and data drift',
    catchup=False,
    tags=['mlops', 'monitoring', 'drift-detection', 'retraining'],
    max_active_runs=1,
) as dag:
    
    # Start monitoring
    start_monitoring = BashOperator(
        task_id='start_monitoring',
        bash_command='echo "Starting drift and performance monitoring..."',
        dag=dag
    )
    
    # Check model performance
    check_performance = PythonOperator(
        task_id='check_model_performance',
        python_callable=check_model_performance,
        dag=dag
    )
    
    # Check data drift
    check_drift = PythonOperator(
        task_id='check_data_drift',
        python_callable=check_data_drift,
        dag=dag
    )
    
    # Evaluate retraining need
    evaluate_retraining = PythonOperator(
        task_id='evaluate_retraining_need',
        python_callable=evaluate_retraining_need,
        dag=dag
    )
    
    # Branch decision
    retraining_decision = BranchPythonOperator(
        task_id='retraining_decision',
        python_callable=should_trigger_retraining,
        dag=dag
    )
    
    # Trigger retraining pipeline
    trigger_retraining = PythonOperator(
        task_id='trigger_retraining_pipeline',
        python_callable=trigger_retraining_pipeline,
        dag=dag
    )

    launch_integrated_pipeline = TriggerDagRunOperator(
        task_id='launch_integrated_pipeline',
        trigger_dag_id='integrated_mlops_pipeline',
        conf="{{ ti.xcom_pull(task_ids='trigger_retraining_pipeline')['trigger_params']['conf'] | tojson }}",
        reset_dag_run=False,
        wait_for_completion=False,
        dag=dag,
    )
    
    # Skip retraining
    skip_retraining = BashOperator(
        task_id='skip_retraining',
        bash_command='echo "No retraining needed at this time."',
        dag=dag
    )
    
    # Send notifications
    retraining_notification = PythonOperator(
        task_id='send_retraining_notification',
        python_callable=send_retraining_notification,
        trigger_rule='one_success',
        dag=dag
    )
    
    no_retraining_notification = PythonOperator(
        task_id='send_no_retraining_notification',
        python_callable=send_no_retraining_notification,
        trigger_rule='one_success',
        dag=dag
    )
    
    # Define task dependencies
    start_monitoring >> [check_performance, check_drift]
    [check_performance, check_drift] >> evaluate_retraining
    evaluate_retraining >> retraining_decision
    retraining_decision >> [trigger_retraining, skip_retraining]
    trigger_retraining >> launch_integrated_pipeline >> retraining_notification
    skip_retraining >> no_retraining_notification
