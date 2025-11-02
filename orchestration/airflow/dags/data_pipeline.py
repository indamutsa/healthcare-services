"""
Clinical Data Pipeline DAG
Main workflow for processing clinical trial data through the MLOps pipeline
"""

from datetime import datetime, timedelta
import logging
import json
import os
from pathlib import Path
from typing import Any, Dict
import pandas as pd
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.dummy import DummyOperator
from airflow.operators.bash import BashOperator
from airflow.utils.dates import days_ago

# Import component implementations for realistic processing
from orchestration.kubeflow.components.data_validation import validate_data as component_validate
from orchestration.kubeflow.components.feature_engineering import engineer_features
from orchestration.kubeflow.components.train_model import train_model as component_train_model
from orchestration.kubeflow.components.evaluate_model import evaluate_model as component_evaluate_model

# Import custom operators
try:
    from orchestration.airflow.plugins.kubeflow_operator import SparkSubmitOperator, SparkJobStatusSensor
    from orchestration.airflow.plugins.mlflow_operator import MLflowCreateExperimentOperator, MLflowLogModelOperator, MLflowRegisterModelOperator
    from orchestration.airflow.plugins.slack_notifier import KafkaTopicMonitorOperator, KafkaDataValidatorOperator
    CUSTOM_OPERATORS_AVAILABLE = True
except ImportError:
    try:
        # Fallback for direct import in container
        from plugins.kubeflow_operator import SparkSubmitOperator, SparkJobStatusSensor
        from plugins.mlflow_operator import MLflowCreateExperimentOperator, MLflowLogModelOperator, MLflowRegisterModelOperator
        from plugins.slack_notifier import KafkaTopicMonitorOperator, KafkaDataValidatorOperator
        CUSTOM_OPERATORS_AVAILABLE = True
    except ImportError:
        CUSTOM_OPERATORS_AVAILABLE = False


def _resolve_data_source() -> str:
    repo_root = Path(__file__).resolve().parents[3]
    candidates = [
        Path(os.getenv("CLINICAL_DATA_SOURCE", "")),
        repo_root / "data" / "bronze" / "clinical_vitals" / "date=2025-10-30" / "clinical_vitals_sample.parquet",
        Path("/opt/airflow/dags/data/bronze/clinical_vitals/date=2025-10-30/clinical_vitals_sample.parquet"),
    ]
    for candidate in candidates:
        if candidate and candidate.exists():
            return str(candidate)
    return ""


def _resolve_artifact_root() -> Path:
    repo_root = Path(__file__).resolve().parents[3]
    candidates = [
        Path(os.getenv("CLINICAL_ARTIFACT_ROOT", "")),
        repo_root / "data" / "artifacts" / "airflow",
        Path("/opt/airflow/dags/data/artifacts"),
    ]
    for candidate in candidates:
        if not candidate:
            continue
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            return candidate
        except PermissionError:
            continue
    fallback = Path("/tmp/clinical_artifacts")
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


DATA_SOURCE_PATH = _resolve_data_source()
ARTIFACT_ROOT = _resolve_artifact_root()


def _compute_validation_split(df: pd.DataFrame, validation_fraction: float = 0.2) -> Dict[str, pd.DataFrame]:
    """Return train/validation dataframes honoring minimum sizes."""
    validation_fraction = max(min(validation_fraction, 0.5), 0.05)
    validation_size = max(int(len(df) * validation_fraction), 1)
    validation_df = df.sample(validation_size, random_state=42)
    training_df = df.drop(validation_df.index)

    if training_df.empty:
        training_df = validation_df.copy()

    return {
        "train": training_df.reset_index(drop=True),
        "validation": validation_df.reset_index(drop=True),
    }


def validate_clinical_data(**_: Dict[str, Any]) -> Dict[str, Any]:
    """Validate incoming clinical data using the shared component."""
    validation_result = component_validate(
        input_data_path=DATA_SOURCE_PATH,
        fail_on_error=False,
    )
    return {
        "is_valid": validation_result.is_valid,
        "report_path": validation_result.validation_report.get("report_path"),
        "total_records": validation_result.validation_report.get("total_records"),
        "invalid_rows": validation_result.validation_report.get("invalid_rows"),
    }


def extract_features(**_: Dict[str, Any]) -> Dict[str, Any]:
    """Extract features from clinical data and store them on disk."""
    output_path = ARTIFACT_ROOT / "engineered_features.parquet"
    feature_result = engineer_features(
        input_data_path=DATA_SOURCE_PATH,
        feature_config_path=None,
        output_features_path=str(output_path),
    )
    return {
        "features_path": feature_result.features_path,
        "feature_count": feature_result.feature_count,
        "feature_summary_path": feature_result.feature_summary_path,
    }


def prepare_training_split(**context: Dict[str, Any]) -> Dict[str, Any]:
    """Persist train/validation splits for downstream components."""
    ti = context["ti"]
    features_info = ti.xcom_pull(task_ids="extract_features") or {}
    features_path = features_info.get("features_path")

    if not features_path or not Path(features_path).exists():
        logging.warning("No engineered features found; skipping train/validation split.")
        return {}

    features_df = pd.read_parquet(features_path)
    split = _compute_validation_split(
        features_df,
        validation_fraction=float(os.getenv("CLINICAL_VALIDATION_SPLIT", "0.2")),
    )

    training_path = ARTIFACT_ROOT / "training_features.parquet"
    validation_path = ARTIFACT_ROOT / "validation_features.parquet"
    split["train"].to_parquet(training_path, index=False)
    split["validation"].to_parquet(validation_path, index=False)

    logging.info(
        "Persisted train/validation split to %s and %s",
        training_path,
        validation_path,
    )

    return {
        "training_path": str(training_path),
        "validation_path": str(validation_path),
        "training_rows": int(split["train"].shape[0]),
        "validation_rows": int(split["validation"].shape[0]),
    }


def train_model(**context: Dict[str, Any]) -> Dict[str, Any]:
    """Train machine learning model using engineered features."""
    ti = context["ti"]
    split_info = ti.xcom_pull(task_ids="prepare_training_split") or {}
    training_path = split_info.get("training_path")
    validation_path = split_info.get("validation_path")
    features_info = ti.xcom_pull(task_ids="extract_features") or {}
    fallback_features_path = features_info.get("features_path", str(ARTIFACT_ROOT / "engineered_features.parquet"))
    model_output_path = ARTIFACT_ROOT / "clinical_trial_predictor.joblib"

    training_result = component_train_model(
        training_data_path=training_path or fallback_features_path,
        validation_data_path=validation_path or fallback_features_path,
        model_type="random_forest",
        hyperparameters=None,
        output_model_path=str(model_output_path),
    )
    return {
        "model_path": training_result.model_path,
        "metrics_path": training_result.metrics_path,
        "metrics": training_result.metrics,
        "feature_importances_path": training_result.feature_importances_path,
        "preprocessor_path": training_result.preprocessor_path,
        "training_features_path": training_result.training_features_path,
    }


def evaluate_model(**context: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate model performance on the held-out slice."""
    ti = context["ti"]
    model_info = ti.xcom_pull(task_ids="train_model") or {}
    features_info = ti.xcom_pull(task_ids="extract_features") or {}
    split_info = ti.xcom_pull(task_ids="prepare_training_split") or {}

    evaluation_path = ARTIFACT_ROOT / "evaluation_report.json"
    evaluation_result = component_evaluate_model(
        model_path=model_info.get("model_path"),
        test_data_path=split_info.get("validation_path") or features_info.get("features_path"),
        metrics_output_path=str(evaluation_path),
    )

    return {
        "metrics": evaluation_result.metrics,
        "passed_threshold": evaluation_result.passed_threshold,
        "evaluation_report_path": evaluation_result.evaluation_report_path,
    }


def deploy_model(**context: Dict[str, Any]) -> Dict[str, Any]:
    """Generate a deployment manifest to emulate progressive delivery."""
    ti = context["ti"]
    model_info = ti.xcom_pull(task_ids="train_model") or {}
    evaluation_info = ti.xcom_pull(task_ids="evaluate_model") or {}
    manifest_path = ARTIFACT_ROOT / "deployment_manifest.json"

    manifest = {
        "model_path": model_info.get("model_path"),
        "evaluation_report": evaluation_info.get("evaluation_report_path"),
        "timestamp": datetime.utcnow().isoformat(),
        "status": "staged" if evaluation_info.get("passed_threshold") else "hold",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2))

    return {
        "deployment_manifest": str(manifest_path),
        "deployment_status": manifest["status"],
    }


# Default arguments for the DAG
default_args = {
    'owner': 'clinical_trials_team',
    'depends_on_past': False,
    'start_date': days_ago(1),
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

# Define the DAG
with DAG(
    'clinical_data_pipeline',
    default_args=default_args,
    description='End-to-end clinical data processing and model training pipeline',
    schedule_interval=timedelta(hours=6),  # Run every 6 hours
    catchup=False,
    tags=['clinical_trials', 'mlops', 'data_pipeline'],
) as dag:
    
    # Start of pipeline
    start_pipeline = DummyOperator(
        task_id='start_pipeline'
    )
    
    # Data validation
    validate_data = PythonOperator(
        task_id='validate_clinical_data',
        python_callable=validate_clinical_data
    )
    
    # Kafka monitoring
    if CUSTOM_OPERATORS_AVAILABLE:
        monitor_kafka = KafkaTopicMonitorOperator(
            task_id='monitor_kafka_topics',
            kafka_connection_id='kafka_default',
            topics=['clinical_data', 'lab_results'],
            expected_message_rate=100
        )
    else:
        monitor_kafka = DummyOperator(
            task_id='monitor_kafka_topics'
        )
    
    # Spark data processing
    if CUSTOM_OPERATORS_AVAILABLE:
        spark_data_processing = SparkSubmitOperator(
            task_id='spark_data_processing',
            spark_app_path='/opt/airflow/dags/spark_jobs/clinical_data_processor.py',
            app_name='clinical_data_processor',
            app_args=['--date', '{{ ds }}']
        )
    else:
        spark_data_processing = DummyOperator(
            task_id='spark_data_processing'
        )
    
    # Feature engineering
    extract_features_task = PythonOperator(
        task_id='extract_features',
        python_callable=extract_features
    )

    prepare_split_task = PythonOperator(
        task_id='prepare_training_split',
        python_callable=prepare_training_split
    )
    
    # MLflow experiment setup
    if CUSTOM_OPERATORS_AVAILABLE:
        setup_mlflow_experiment = MLflowCreateExperimentOperator(
            task_id='setup_mlflow_experiment',
            experiment_name='clinical_trials_model_training',
            tags={'pipeline': 'clinical_data', 'version': '1.0'}
        )
    else:
        setup_mlflow_experiment = DummyOperator(
            task_id='setup_mlflow_experiment'
        )
    
    # Model training
    train_model_task = PythonOperator(
        task_id='train_model',
        python_callable=train_model
    )
    
    # Model evaluation
    evaluate_model_task = PythonOperator(
        task_id='evaluate_model',
        python_callable=evaluate_model
    )
    
    # Model registration (if custom operators available)
    if CUSTOM_OPERATORS_AVAILABLE:
        register_model = MLflowRegisterModelOperator(
            task_id='register_model',
            run_id='{{ task_instance.xcom_pull(task_ids=\"train_model\") }}',
            model_name='clinical_trials_prediction_model',
            stage='Staging',
            description='Clinical trials prediction model trained on patient data'
        )
    else:
        register_model = DummyOperator(
            task_id='register_model'
        )
    
    # Model deployment
    deploy_model_task = PythonOperator(
        task_id='deploy_model',
        python_callable=deploy_model
    )
    
    # Data quality validation
    if CUSTOM_OPERATORS_AVAILABLE:
        validate_data_quality = KafkaDataValidatorOperator(
            task_id='validate_data_quality',
            topic='clinical_data',
            sample_size=20
        )
    else:
        validate_data_quality = DummyOperator(
            task_id='validate_data_quality'
        )
    
    # End of pipeline
    end_pipeline = DummyOperator(
        task_id='end_pipeline'
    )
    
    # Define task dependencies
    start_pipeline >> [validate_data, monitor_kafka]
    
    validate_data >> spark_data_processing
    monitor_kafka >> spark_data_processing
    
    spark_data_processing >> extract_features_task
    
    extract_features_task >> [prepare_split_task, setup_mlflow_experiment]
    
    [prepare_split_task, setup_mlflow_experiment] >> train_model_task
    
    train_model_task >> evaluate_model_task
    
    evaluate_model_task >> register_model
    
    register_model >> deploy_model_task
    
    deploy_model_task >> validate_data_quality
    
    validate_data_quality >> end_pipeline
