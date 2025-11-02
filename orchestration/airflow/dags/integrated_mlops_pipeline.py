"""
Integrated MLOps Pipeline DAG
Complete end-to-end pipeline: Data → Versioning → Training → Registry → Serving → Monitoring → Retraining
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.operators.dummy import DummyOperator
from airflow.operators.branch import BranchPythonOperator
from airflow.providers.http.operators.http import HttpSensor
from airflow.providers.http.sensors.http import HttpSensor
from airflow.providers.slack.operators.slack import SlackAPIPostOperator
from airflow.providers.slack.notifications.slack import send_slack_notification
from airflow.operators.trigger_dagrun import TriggerDagRunOperator
from airflow.utils.dates import days_ago
import mlflow
import requests
import json
import yaml
import boto3
import os
from typing import Dict, Any, Optional
from pathlib import Path
import logging
import time

# Configuration
DEFAULT_ARGS = {
    'owner': 'mlops-team',
    'depends_on_past': False,
    'start_date': days_ago(1),
    'email_on_failure': True,
    'email_on_retry': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
    'catchup': False,
    'on_failure_callback': send_slack_notification(
        slack_conn_id='slack_default',
        text="MLOps pipeline failed! Check Airflow UI for details.",
        channel="#mlops-alerts"
    )
}

# Constants
MLFLOW_TRACKING_URI = "http://mlflow:5000"
KUBEFLOW_HOST = "http://ml-pipeline-ml-pipeline.kubeflow.svc.cluster.local:8888"
S3_ENDPOINT = "http://minio:9000"
FEATURES_BUCKET = "clinical-features"
MODELS_BUCKET = "clinical-models"
DVC_REPO_PATH = "/opt/airflow/dags/data"


def get_mlflow_client():
    """Get MLflow client"""
    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    return mlflow.tracking.MlflowClient()


def get_s3_client():
    """Get S3 client for MinIO"""
    return boto3.client(
        's3',
        endpoint_url=S3_ENDPOINT,
        aws_access_key_id='minioadmin',
        aws_secret_access_key='minioadmin',
        region_name='us-east-1'
    )


def check_data_pipeline_completion(**context) -> bool:
    """Check if data pipeline has completed successfully"""
    try:
        # Check if latest data is available in S3 (MinIO)
        try:
            s3_client = get_s3_client()
            response = s3_client.list_objects_v2(
                Bucket=FEATURES_BUCKET,
                Prefix='processed/',
                MaxKeys=1
            )

            if 'Contents' in response and response['Contents']:
                latest_data = response['Contents'][0]
                data_timestamp = latest_data['LastModified']

                time_diff = datetime.now(data_timestamp.tzinfo) - data_timestamp
                if time_diff.total_seconds() < 3600:  # 1 hour
                    logging.info(f"Fresh MinIO features available from: {data_timestamp}")
                    return True
        except Exception as minio_error:
            logging.warning("MinIO check failed or is unavailable: %s", minio_error)

        # Fallback: inspect local artifact directories produced by the data pipeline
        env_feature_path = os.getenv("CLINICAL_PIPELINE_FEATURE_PATH")
        candidate_paths = []
        if env_feature_path:
            candidate_paths.append(Path(env_feature_path))
        candidate_paths.extend([
            Path("/opt/airflow/dags/data/artifacts/training_features.parquet"),
            Path("/opt/airflow/dags/data/artifacts/engineered_features.parquet"),
            Path("/tmp/clinical_artifacts/training_features.parquet"),
            Path("/tmp/clinical_artifacts/engineered_features.parquet"),
        ])

        now = datetime.utcnow()
        for candidate in candidate_paths:
            if candidate and candidate.exists():
                modified = datetime.utcfromtimestamp(candidate.stat().st_mtime)
                if (now - modified).total_seconds() < 3600:
                    logging.info("Fresh local features detected at %s (modified %s)", candidate, modified)
                    return True

        logging.info("No fresh data artifacts detected in MinIO or local storage.")
        return False

    except Exception as e:
        logging.error(f"Error checking data pipeline completion: {e}")
        return False


def create_dvc_version(**context) -> Dict[str, Any]:
    """Create DVC version for current data state"""
    try:
        execution_date = context['ds']
        
        # Create version tag with timestamp
        version_tag = f"data_{execution_date.replace('-', '')}"
        
        # Add all data layers to DVC
        dvc_commands = [
            f"cd {DVC_REPO_PATH}",
            "dvc add data/bronze/clinical_trials.parquet",
            "dvc add data/silver/processed_features.parquet", 
            "dvc add data/gold/training_dataset.parquet",
            "dvc add data/features/latest_features.parquet",
            f"dvc commit -m 'Data version {version_tag}'",
            "dvc push"
        ]
        
        for cmd in dvc_commands:
            result = os.system(cmd)
            if result != 0:
                raise Exception(f"DVC command failed: {cmd}")
        
        # Git commit for version tracking
        git_commands = [
            f"cd {DVC_REPO_PATH}",
            "git add .",
            f"git commit -m 'Automated data version {version_tag}'",
            f"git tag v{version_tag}",
            "git push origin main",
            f"git push origin v{version_tag}"
        ]
        
        for cmd in git_commands:
            result = os.system(cmd)
            if result != 0:
                raise Exception(f"Git command failed: {cmd}")
        
        result = {
            "version_created": True,
            "version_tag": version_tag,
            "timestamp": datetime.now().isoformat()
        }
        
        logging.info(f"DVC version created: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error creating DVC version: {e}")
        return {"version_created": False, "error": str(e)}


def submit_kubeflow_pipeline(**context) -> Dict[str, Any]:
    """Submit training pipeline to Kubeflow"""
    try:
        execution_date = context['ds']
        version_tag = f"data_{execution_date.replace('-', '')}"
        
        # Load Kubeflow pipeline configuration
        pipeline_config = {
            "pipeline_name": "clinical_training_pipeline",
            "pipeline_version": "latest",
            "experiment_name": f"clinical_trials_training_{execution_date}",
            "parameters": {
                "data_path": f"s3://{FEATURES_BUCKET}/processed/",
                "model_name": "clinical_trial_predictor",
                "model_type": "random_forest",
                "max_trials": 100,
                "cv_folds": 5,
                "random_state": 42,
                "data_version": version_tag
            }
        }
        
        # Submit pipeline via Kubeflow API
        headers = {"Content-Type": "application/json"}
        
        response = requests.post(
            f"{KUBEFLOW_HOST}/pipeline/apis/v1beta1/runs",
            headers=headers,
            json=pipeline_config,
            timeout=30
        )
        
        if response.status_code != 200:
            raise Exception(f"Kubeflow pipeline submission failed: {response.text}")
        
        run_id = response.json().get("run_id")
        
        result = {
            "pipeline_submitted": True,
            "run_id": run_id,
            "pipeline_name": pipeline_config["pipeline_name"],
            "experiment_name": pipeline_config["experiment_name"],
            "timestamp": datetime.now().isoformat()
        }
        
        logging.info(f"Kubeflow pipeline submitted: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error submitting Kubeflow pipeline: {e}")
        return {"pipeline_submitted": False, "error": str(e)}


def monitor_kubeflow_run(**context) -> Dict[str, Any]:
    """Monitor Kubeflow pipeline execution"""
    try:
        ti = context['ti']
        previous_result = ti.xcom_pull(task_ids='submit_kubeflow_pipeline')
        run_id = previous_result.get("run_id")
        
        if not run_id:
            raise Exception("No Kubeflow run ID found")
        
        # Poll for pipeline completion
        max_wait_time = 3600  # 1 hour
        poll_interval = 30  # 30 seconds
        elapsed_time = 0
        
        while elapsed_time < max_wait_time:
            response = requests.get(
                f"{KUBEFLOW_HOST}/pipeline/apis/v1beta1/runs/{run_id}",
                timeout=30
            )
            
            if response.status_code == 200:
                run_status = response.json()
                status = run_status.get("status", "Unknown")
                
                logging.info(f"Kubeflow pipeline status: {status}")
                
                if status == "Succeeded":
                    # Get model metrics and artifacts
                    metrics = extract_pipeline_metrics(run_status)
                    artifacts = extract_pipeline_artifacts(run_status)
                    
                    result = {
                        "run_completed": True,
                        "status": status,
                        "run_id": run_id,
                        "metrics": metrics,
                        "artifacts": artifacts,
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    logging.info(f"Kubeflow pipeline completed: {result}")
                    return result
                
                elif status in ["Failed", "Error"]:
                    result = {
                        "run_completed": False,
                        "status": status,
                        "error": run_status.get("error", "Unknown error"),
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    logging.error(f"Kubeflow pipeline failed: {result}")
                    return result
            
            time.sleep(poll_interval)
            elapsed_time += poll_interval
        
        # Timeout
        result = {
            "run_completed": False,
            "status": "Timeout",
            "error": f"Pipeline did not complete within {max_wait_time} seconds",
            "timestamp": datetime.now().isoformat()
        }
        
        logging.error(f"Kubeflow pipeline timeout: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error monitoring Kubeflow run: {e}")
        return {"run_completed": False, "error": str(e)}


def extract_pipeline_metrics(run_status: Dict) -> Dict[str, Any]:
    """Extract metrics from Kubeflow pipeline run"""
    metrics = {}
    
    # Extract metrics from pipeline components
    components = run_status.get("pipeline_runtime", {}).get("manifest", {}).get("components", [])
    
    for component in components:
        name = component.get("name", "")
        if "evaluate_model" in name.lower():
            eval_metrics = component.get("outputs", {}).get("metrics", {})
            metrics.update({
                "accuracy": eval_metrics.get("accuracy", 0),
                "precision": eval_metrics.get("precision", 0),
                "recall": eval_metrics.get("recall", 0),
                "f1_score": eval_metrics.get("f1_score", 0),
                "auc": eval_metrics.get("auc", 0)
            })
        elif "train_model" in name.lower():
            train_metrics = component.get("outputs", {}).get("metrics", {})
            metrics.update({
                "training_accuracy": train_metrics.get("train_accuracy", 0),
                "validation_accuracy": train_metrics.get("val_accuracy", 0),
                "training_time": train_metrics.get("training_time", 0)
            })
    
    return metrics


def extract_pipeline_artifacts(run_status: Dict) -> Dict[str, Any]:
    """Extract model artifacts from Kubeflow pipeline run"""
    artifacts = {}
    
    components = run_status.get("pipeline_runtime", {}).get("manifest", {}).get("components", [])
    
    for component in components:
        name = component.get("name", "")
        if "train_model" in name.lower():
            outputs = component.get("outputs", {})
            artifacts.update({
                "model_path": outputs.get("model_path"),
                "features_path": outputs.get("training_features_path") or outputs.get("features_path"),
                "preprocessor_path": outputs.get("preprocessor_path"),
                "metrics_path": outputs.get("metrics_path"),
                "feature_importances_path": outputs.get("feature_importances_path")
            })
    
    return artifacts


def register_model_in_mlflow(**context) -> Dict[str, Any]:
    """Register trained model in MLflow Model Registry"""
    try:
        ti = context['ti']
        previous_result = ti.xcom_pull(task_ids='monitor_kubeflow_run')
        
        if not previous_result.get("run_completed"):
            raise Exception("Cannot register model - pipeline did not complete successfully")
        
        metrics = previous_result.get("metrics", {})
        artifacts = previous_result.get("artifacts", {})
        execution_date = context['ds']
        
        # MLflow client
        mlflow_client = get_mlflow_client()
        
        # Create experiment if doesn't exist
        experiment_name = f"clinical_trials_training_{execution_date}"
        try:
            experiment = mlflow.get_experiment_by_name(experiment_name)
            if experiment is None:
                mlflow.create_experiment(experiment_name)
                experiment = mlflow.get_experiment_by_name(experiment_name)
        except Exception as e:
            logging.warning(f"Experiment creation warning: {e}")
        
        # Register model with artifacts
        model_name = "clinical_trial_predictor"
        run_name = f"training_run_{execution_date}_{datetime.now().strftime('%H%M%S')}"
        
        with mlflow.start_run(run_name=run_name, experiment_id=experiment.experiment_id) as run:
            # Log parameters
            mlflow.log_param("model_type", "random_forest")
            mlflow.log_param("training_date", execution_date)
            mlflow.log_param("pipeline_run_id", previous_result.get("run_id"))
            
            # Log metrics
            for metric_name, metric_value in metrics.items():
                mlflow.log_metric(metric_name, metric_value)
            
            # Log artifacts
            if artifacts.get("model_path"):
                mlflow.log_artifact(artifacts["model_path"], artifact_path="model")
            if artifacts.get("features_path"):
                mlflow.log_artifact(artifacts["features_path"], artifact_path="features")
            if artifacts.get("preprocessor_path"):
                mlflow.log_artifact(artifacts["preprocessor_path"], artifact_path="preprocessor")
            if artifacts.get("metrics_path"):
                mlflow.log_artifact(artifacts["metrics_path"], artifact_path="evaluation")
            if artifacts.get("feature_importances_path"):
                mlflow.log_artifact(artifacts["feature_importances_path"], artifact_path="explainability")
            
            # Register model in Model Registry
            model_uri = f"runs:/{run.info.run_id}/model"
            
            # Determine model version and stage
            model_info = mlflow_client.search_model_versions(f"name='{model_name}'")
            next_version = len(model_info) + 1 if model_info else 1
            
            # Register new version
            model_version = mlflow_client.create_model_version(
                name=model_name,
                source=model_uri,
                run_id=run.info.run_id
            )
            
            # Transition to Staging for validation
            mlflow_client.transition_model_version_stage(
                name=model_name,
                version=model_version.version,
                stage="Staging"
            )
            
            result = {
                "model_registered": True,
                "model_name": model_name,
                "model_version": model_version.version,
                "model_stage": "Staging",
                "run_id": run.info.run_id,
                "experiment_id": experiment.experiment_id,
                "metrics": metrics,
                "timestamp": datetime.now().isoformat()
            }
            
            logging.info(f"Model registered in MLflow: {result}")
            return result
            
    except Exception as e:
        logging.error(f"Error registering model in MLflow: {e}")
        return {"model_registered": False, "error": str(e)}


def validate_model_performance(**context) -> Dict[str, Any]:
    """Validate model performance against thresholds"""
    try:
        ti = context['ti']
        previous_result = ti.xcom_pull(task_ids='register_model_in_mlflow')
        metrics = previous_result.get("metrics", {})
        
        # Performance thresholds
        thresholds = {
            "min_accuracy": 0.75,
            "min_precision": 0.70,
            "min_recall": 0.70,
            "min_f1_score": 0.70,
            "min_auc": 0.80
        }
        
        # Check each metric
        validation_results = {}
        for metric, threshold in thresholds.items():
            metric_name = metric.replace("min_", "")
            actual_value = metrics.get(metric_name, 0)
            validation_results[metric_name] = {
                "actual": actual_value,
                "threshold": threshold,
                "passed": actual_value >= threshold
            }
        
        # Overall validation decision
        all_passed = all(result["passed"] for result in validation_results.values())
        
        result = {
            "validation_passed": all_passed,
            "validation_results": validation_results,
            "recommendation": "deploy" if all_passed else "reject",
            "timestamp": datetime.now().isoformat()
        }
        
        logging.info(f"Model validation result: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error validating model performance: {e}")
        return {"validation_passed": False, "error": str(e)}


def deploy_model_to_kserve(**context) -> Dict[str, Any]:
    """Deploy model to KServe with progressive delivery"""
    try:
        ti = context['ti']
        validation_result = ti.xcom_pull(task_ids='validate_model_performance')
        
        if not validation_result.get("validation_passed"):
            raise Exception("Model validation failed - not deploying to KServe")
        
        registration_result = ti.xcom_pull(task_ids='register_model_in_mlflow')
        model_name = registration_result.get("model_name")
        model_version = registration_result.get("model_version")
        
        # Create KServe InferenceService manifest
        inference_service = {
            "apiVersion": "serving.kserve.io/v1beta1",
            "kind": "InferenceService",
            "metadata": {
                "name": model_name,
                "namespace": "kserve-system",
                "labels": {
                    "model-version": str(model_version),
                    "deployed-by": "mlops-pipeline",
                    "deployment-date": context['ds']
                }
            },
            "spec": {
                "predictor": {
                    "model": {
                        "modelFormat": {
                            "name": "sklearn"
                        },
                        "runtime": "kserve-mlflow",
                        "protocolVersion": "v1",
                        "storageUri": f"mlflow:{model_name}:{model_version}"
                    },
                    "serviceAccountName": "kserve-controller",
                    "resources": {
                        "requests": {
                            "cpu": "200m",
                            "memory": "512Mi"
                        },
                        "limits": {
                            "cpu": "1000m",
                            "memory": "2Gi"
                        }
                    },
                    "minReplicas": 1,
                    "maxReplicas": 3,
                    "explainer": {
                        "type": "aix",
                        "config": {}
                    }
                }
            }
        }
        
        # Create Argo Rollout for progressive delivery
        rollout_manifest = {
            "apiVersion": "argoproj.io/v1alpha1",
            "kind": "Rollout",
            "metadata": {
                "name": f"{model_name}-rollout",
                "namespace": "kserve-system",
                "labels": {
                    "app": model_name,
                    "model-version": str(model_version)
                }
            },
            "spec": {
                "replicas": 2,
                "strategy": {
                    "canary": {
                        "steps": [
                            {"setWeight": 20},
                            {"pause": {"duration": "5m"}},
                            {"setWeight": 50},
                            {"pause": {"duration": "5m"}},
                            {"setWeight": 80},
                            {"pause": {"duration": "5m"}}
                        ],
                        "canaryService": f"{model_name}-canary",
                        "stableService": f"{model_name}-stable",
                        "trafficRouting": {
                            "istio": {
                                "virtualService": {
                                    "name": f"{model_name}-vs",
                                    "routes": ["primary"]
                                }
                            }
                        },
                        "analysis": {
                            "templates": [
                                {"templateName": "model-performance-analysis"}
                            ],
                            "args": [
                                {"name": "service-name", "value": f"{model_name}-canary"}
                            ]
                        }
                    }
                },
                "selector": {
                    "matchLabels": {
                        "app": model_name,
                        "model-version": str(model_version)
                    }
                },
                "template": {
                    "metadata": {
                        "labels": {
                            "app": model_name,
                            "model-version": str(model_version)
                        }
                    },
                    "spec": {
                        "containers": [
                            {
                                "name": "model-container",
                                "image": "kserve/sklearnserver:v0.11.0",
                                "ports": [
                                    {"containerPort": 8080, "name": "http"}
                                ],
                                "env": [
                                    {"name": "MODEL_NAME", "value": model_name},
                                    {"name": "MODEL_BASE_PATH", "value": "/mnt/models"}
                                ],
                                "resources": {
                                    "requests": {
                                        "cpu": "100m",
                                        "memory": "256Mi"
                                    },
                                    "limits": {
                                        "cpu": "500m",
                                        "memory": "512Mi"
                                    }
                                }
                            }
                        ]
                    }
                }
            }
        }
        
        # Apply manifests to Kubernetes
        import subprocess
        import tempfile
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(inference_service, f, default_flow_style=False)
            inference_service_file = f.name
            
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(rollout_manifest, f, default_flow_style=False)
            rollout_file = f.name
        
        # Apply KServe InferenceService
        result = subprocess.run(
            ["kubectl", "apply", "-f", inference_service_file],
            capture_output=True,
            text=True
        )
        
        if result.returncode != 0:
            raise Exception(f"KServe deployment failed: {result.stderr}")
        
        # Apply Argo Rollout
        result = subprocess.run(
            ["kubectl", "apply", "-f", rollout_file],
            capture_output=True,
            text=True
        )
        
        if result.returncode != 0:
            raise Exception(f"Argo Rollout deployment failed: {result.stderr}")
        
        # Clean up temporary files
        os.unlink(inference_service_file)
        os.unlink(rollout_file)
        
        deployment_result = {
            "deployment_successful": True,
            "model_name": model_name,
            "model_version": model_version,
            "inference_service": f"{model_name}.kserve-system.svc.cluster.local",
            "canary_service": f"{model_name}-canary.kserve-system.svc.cluster.local",
            "stable_service": f"{model_name}-stable.kserve-system.svc.cluster.local",
            "timestamp": datetime.now().isoformat()
        }
        
        logging.info(f"Model deployed successfully: {deployment_result}")
        return deployment_result
        
    except Exception as e:
        logging.error(f"Error deploying model to KServe: {e}")
        return {"deployment_successful": False, "error": str(e)}


def wait_for_deployment_validation(**context) -> Dict[str, Any]:
    """Wait for KServe deployment to be ready and validated"""
    try:
        ti = context['ti']
        deployment_result = ti.xcom_pull(task_ids='deploy_model_to_kserve')
        
        if not deployment_result.get("deployment_successful"):
            raise Exception("Deployment failed - cannot wait for validation")
        
        model_name = deployment_result.get("model_name")
        
        # Wait for InferenceService to be ready
        max_wait_time = 600  # 10 minutes
        poll_interval = 30  # 30 seconds
        elapsed_time = 0
        
        while elapsed_time < max_wait_time:
            # Check InferenceService status
            result = subprocess.run(
                ["kubectl", "get", "inferenceservice", model_name, "-n", "kserve-system", "-o", "json"],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                service_info = json.loads(result.stdout)
                conditions = service_info.get("status", {}).get("conditions", [])
                
                # Check if Ready condition is True
                ready_condition = next(
                    (cond for cond in conditions if cond.get("type") == "Ready"),
                    None
                )
                
                if ready_condition and ready_condition.get("status") == "True":
                    # Get service URL
                    url = service_info.get("status", {}).get("url")
                    
                    validation_result = {
                        "validation_successful": True,
                        "service_ready": True,
                        "service_url": url,
                        "model_name": model_name,
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    logging.info(f"Deployment validation successful: {validation_result}")
                    return validation_result
            
            time.sleep(poll_interval)
            elapsed_time += poll_interval
        
        # Timeout
        result = {
            "validation_successful": False,
            "service_ready": False,
            "error": f"Deployment validation timeout after {max_wait_time} seconds",
            "timestamp": datetime.now().isoformat()
        }
        
        logging.error(f"Deployment validation timeout: {result}")
        return result
        
    except Exception as e:
        logging.error(f"Error validating deployment: {e}")
        return {"validation_successful": False, "error": str(e)}


def should_proceed_with_deployment(**context) -> str:
    """Branch decision: proceed with deployment or skip"""
    try:
        ti = context['ti']
        validation_result = ti.xcom_pull(task_ids='validate_model_performance')
        
        if validation_result.get("validation_passed"):
            return "deploy_to_production"
        else:
            return "skip_deployment"
            
    except Exception as e:
        logging.error(f"Error in deployment decision: {e}")
        return "skip_deployment"


def notify_success(**context):
    """Send success notification"""
    try:
        ti = context['ti']
        deployment_result = ti.xcom_pull(task_ids='wait_for_deployment_validation')
        
        message = f"""
🎉 **MLOps Pipeline Completed Successfully!**

**Model:** {deployment_result.get('model_name', 'Unknown')}
**Version:** Latest
**Service URL:** {deployment_result.get('service_url', 'N/A')}
**Canary Service:** {deployment_result.get('canary_service', 'N/A')}
**Stable Service:** {deployment_result.get('stable_service', 'N/A')}

**Timestamp:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

The complete MLOps flow has been executed:
✅ Data Pipeline
✅ DVC Versioning  
✅ Kubeflow Training
✅ MLflow Registry
✅ KServe Deployment
✅ Progressive Delivery
"""
        
        return SlackAPIPostOperator(
            task_id="slack_success",
            slack_conn_id="slack_default",
            channel="#mlops-success",
            text=message
        ).execute(context=context)
        
    except Exception as e:
        logging.error(f"Error sending success notification: {e}")


def notify_failure(**context):
    """Send failure notification"""
    try:
        message = f"""
❌ **MLOps Pipeline Failed**

**Timestamp:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Execution Date:** {context.get('ds', 'Unknown')}
**Error:** Check Airflow UI for detailed error information

The pipeline failed during execution. Please investigate the failure in the Airflow UI.
"""
        
        return SlackAPIPostOperator(
            task_id="slack_failure",
            slack_conn_id="slack_default", 
            channel="#mlops-alerts",
            text=message
        ).execute(context=context)
        
    except Exception as e:
        logging.error(f"Error sending failure notification: {e}")


def skip_deployment_notification(**context):
    """Send notification when deployment is skipped"""
    try:
        message = f"""
⚠️ **Model Deployment Skipped**

**Timestamp:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Reason:** Model performance validation failed

The model did not meet performance thresholds and was not deployed to production.
"""
        
        return SlackAPIPostOperator(
            task_id="slack_skip",
            slack_conn_id="slack_default",
            channel="#mlops-warnings",
            text=message
        ).execute(context=context)
        
    except Exception as e:
        logging.error(f"Error sending skip notification: {e}")


# Create DAG
with DAG(
    dag_id='integrated_mlops_pipeline',
    default_args=DEFAULT_ARGS,
    schedule_interval='@hourly',
    description='Complete end-to-end MLOps pipeline: Data → Version → Train → Register → Deploy → Monitor',
    catchup=False,
    tags=['mlops', 'production', 'clinical-trials'],
    max_active_runs=1,
) as dag:
    
    # Start pipeline
    start_pipeline = DummyOperator(
        task_id='start_pipeline',
        dag=dag
    )
    
    # Check data pipeline completion
    check_data_completion = PythonOperator(
        task_id='check_data_pipeline_completion',
        python_callable=check_data_pipeline_completion,
        dag=dag
    )
    
    # Create DVC version
    create_version = PythonOperator(
        task_id='create_dvc_version',
        python_callable=create_dvc_version,
        dag=dag
    )
    
    # Submit Kubeflow training pipeline
    submit_pipeline = PythonOperator(
        task_id='submit_kubeflow_pipeline',
        python_callable=submit_kubeflow_pipeline,
        dag=dag
    )
    
    # Monitor Kubeflow run
    monitor_pipeline = PythonOperator(
        task_id='monitor_kubeflow_run',
        python_callable=monitor_kubeflow_run,
        dag=dag
    )
    
    # Register model in MLflow
    register_model = PythonOperator(
        task_id='register_model_in_mlflow',
        python_callable=register_model_in_mlflow,
        dag=dag
    )
    
    # Validate model performance
    validate_model = PythonOperator(
        task_id='validate_model_performance',
        python_callable=validate_model_performance,
        dag=dag
    )
    
    # Branch decision
    deployment_decision = BranchPythonOperator(
        task_id='deployment_decision',
        python_callable=should_proceed_with_deployment,
        dag=dag
    )
    
    # Deploy to production
    deploy_to_production = PythonOperator(
        task_id='deploy_model_to_kserve',
        python_callable=deploy_model_to_kserve,
        dag=dag
    )
    
    # Wait for deployment validation
    wait_validation = PythonOperator(
        task_id='wait_for_deployment_validation',
        python_callable=wait_for_deployment_validation,
        dag=dag
    )
    
    # Skip deployment
    skip_deployment = DummyOperator(
        task_id='skip_deployment',
        dag=dag
    )
    
    # Notifications
    success_notification = PythonOperator(
        task_id='notify_success',
        python_callable=notify_success,
        trigger_rule='all_success',
        dag=dag
    )
    
    skip_notification = PythonOperator(
        task_id='skip_deployment_notification',
        python_callable=skip_deployment_notification,
        trigger_rule='one_success',
        dag=dag
    )
    
    failure_notification = PythonOperator(
        task_id='notify_failure',
        python_callable=notify_failure,
        trigger_rule='one_failed',
        dag=dag
    )
    
    # Define task dependencies
    start_pipeline >> check_data_completion >> create_version >> submit_pipeline
    submit_pipeline >> monitor_pipeline >> register_model >> validate_model
    validate_model >> deployment_decision
    deployment_decision >> [deploy_to_production, skip_deployment]
    deploy_to_production >> wait_validation
    
    # Success path
    wait_validation >> success_notification
    
    # Skip path  
    skip_deployment >> skip_notification
    
    # Failure notification for any failure
    [check_data_completion, create_version, submit_pipeline, monitor_pipeline, 
     register_model, validate_model, deploy_to_production, wait_validation] >> failure_notification
