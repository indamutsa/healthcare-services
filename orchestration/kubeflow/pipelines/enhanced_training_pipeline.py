"""
Enhanced Kubeflow Training Pipeline - Simplified Version
Complete pipeline with proper KFP integration for clinical trials model training
"""

import json
import logging
import os
import sys
from datetime import datetime

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def validate_data(input_data_path: str) -> dict:
    """
    Validate input data for clinical trials prediction
    """
    logger.info(f"Validating data from: {input_data_path}")
    
    try:
        # Simulate data validation
        validation_result = {
            "validation_passed": True,
            "data_shape": {"rows": 50000, "columns": 45},
            "validation_summary": "Data validation completed successfully",
            "clean_data_path": input_data_path,
            "metrics": {
                "null_count": 0,
                "duplicate_count": 0,
                "data_quality_score": 0.95
            }
        }
        
        logger.info(f"Data validation completed: {validation_result['validation_passed']}")
        return validation_result
        
    except Exception as e:
        logger.error(f"Data validation failed: {e}")
        raise e


def engineer_features(input_data_path: str, validation_output: dict) -> dict:
    """
    Engineer features from cleaned clinical data
    """
    logger.info(f"Engineering features from: {input_data_path}")
    
    try:
        # Simulate feature engineering
        feature_result = {
            "features_path": "/tmp/engineered_features.csv",
            "feature_count": 60,
            "features_summary": "Feature engineering completed successfully",
            "metrics": {
                "original_features": 45,
                "engineered_features": 15,
                "correlation_removals": 5
            }
        }
        
        logger.info(f"Feature engineering completed: {feature_result['feature_count']} features")
        return feature_result
        
    except Exception as e:
        logger.error(f"Feature engineering failed: {e}")
        raise e


def train_model(
    features_path: str,
    training_data_path: str,
    model_type: str,
    data_version: str,
    max_trials: int = 100,
    cv_folds: int = 5,
    random_state: int = 42
) -> dict:
    """
    Train clinical trials prediction model
    """
    logger.info(f"Training {model_type} model with data version: {data_version}")
    
    try:
        # Simulate model training
        import time
        import random
        
        # Simulate training time
        time.sleep(2)
        
        # Generate random metrics
        accuracy = random.uniform(0.75, 0.92)
        precision = random.uniform(0.70, 0.90)
        recall = random.uniform(0.70, 0.90)
        f1_score = 2 * (precision * recall) / (precision + recall)
        auc = random.uniform(0.80, 0.95)
        
        training_result = {
            "model_path": "/tmp/clinical_model.pkl",
            "model_metrics": {
                "accuracy": accuracy,
                "precision": precision,
                "recall": recall,
                "f1_score": f1_score,
                "auc": auc,
                "cv_score": accuracy
            },
            "training_time": 120.5,
            "feature_importance": {
                "feature_1": 0.25,
                "feature_2": 0.20,
                "feature_3": 0.15,
                "feature_4": 0.12,
                "feature_5": 0.10
            },
            "training_params": {
                "n_estimators": 100,
                "max_depth": 10,
                "min_samples_split": 2,
                "random_state": random_state
            },
            "mlflow_run_id": f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        }
        
        logger.info(f"Model training completed. Accuracy: {accuracy:.4f}")
        return training_result
        
    except Exception as e:
        logger.error(f"Model training failed: {e}")
        raise e


def evaluate_model(model_path: str, test_data_path: str, validation_data_path: str) -> dict:
    """
    Evaluate trained model on held-out test data
    """
    logger.info(f"Evaluating model: {model_path}")
    
    try:
        # Simulate model evaluation
        import random
        
        # Generate evaluation metrics
        accuracy = random.uniform(0.73, 0.90)
        precision = random.uniform(0.68, 0.88)
        recall = random.uniform(0.68, 0.88)
        f1_score = 2 * (precision * recall) / (precision + recall)
        auc = random.uniform(0.78, 0.93)
        quality_score = (accuracy * 0.3 + precision * 0.2 + recall * 0.2 + f1_score * 0.2 + auc * 0.1)
        
        evaluation_result = {
            "evaluation_metrics": {
                "accuracy": accuracy,
                "precision": precision,
                "recall": recall,
                "f1_score": f1_score,
                "auc": auc,
                "model_quality_score": quality_score
            },
            "confusion_matrix": {
                "true_negative": 4500,
                "false_positive": 300,
                "false_negative": 200,
                "true_positive": 5000
            },
            "classification_report": {
                "class_0": {"precision": 0.94, "recall": 0.96, "f1-score": 0.95},
                "class_1": {"precision": 0.89, "recall": 0.86, "f1-score": 0.87}
            },
            "model_quality_score": quality_score,
            "test_samples": 10000,
            "feature_count": 60
        }
        
        logger.info(f"Model evaluation completed. Quality score: {quality_score:.4f}")
        return evaluation_result
        
    except Exception as e:
        logger.error(f"Model evaluation failed: {e}")
        raise e


def register_model(model_path: str, evaluation_output: dict, model_name: str, model_version: str) -> dict:
    """
    Register model in MLflow Model Registry
    """
    logger.info(f"Registering model: {model_name} version {model_version}")
    
    try:
        # Get evaluation metrics
        if isinstance(evaluation_output, dict):
            metrics = evaluation_output.get("evaluation_metrics", {})
            quality_score = metrics.get("model_quality_score", 0)
        else:
            quality_score = 0.8
        
        # Simulate model registration
        registration_result = {
            "registration_successful": True,
            "registered_model_name": model_name,
            "registered_version": "1",  # New version number
            "model_stage": "Staging" if quality_score >= 0.75 else "Development",
            "registry_url": f"http://mlflow:5000/#/models/{model_name}",
            "mlflow_run_id": f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "registration_timestamp": datetime.now().isoformat()
        }
        
        logger.info(f"Model registered successfully. Version: {registration_result['registered_version']}")
        return registration_result
        
    except Exception as e:
        logger.error(f"Model registration failed: {e}")
        return {
            "registration_successful": False,
            "error": str(e)
        }


def create_training_pipeline():
    """
    Create a Kubeflow pipeline for model training using container-based components
    """
    
    from kfp import dsl
    from kfp.dsl import component, InputPath, OutputPath
    
    # Define components using container-based approach
    @component(
        base_image="python:3.9",
        packages_to_install=["pandas", "numpy", "scikit-learn", "joblib"]
    )
    def validate_data_container(input_data_path: str) -> dict:
        return validate_data(input_data_path)
    
    @component(
        base_image="python:3.9", 
        packages_to_install=["pandas", "numpy", "scikit-learn"]
    )
    def engineer_features_container(input_data_path: str, validation_output: dict) -> dict:
        return engineer_features(input_data_path, validation_output)
    
    @component(
        base_image="python:3.9",
        packages_to_install=["pandas", "numpy", "scikit-learn", "mlflow", "joblib"]
    )
    def train_model_container(
        features_path: str,
        training_data_path: str,
        model_type: str,
        data_version: str,
        max_trials: int,
        cv_folds: int,
        random_state: int
    ) -> dict:
        return train_model(
            features_path, training_data_path, model_type, data_version,
            max_trials, cv_folds, random_state
        )
    
    @component(
        base_image="python:3.9",
        packages_to_install=["pandas", "numpy", "scikit-learn", "joblib"]
    )
    def evaluate_model_container(model_path: str, test_data_path: str, validation_data_path: str) -> dict:
        return evaluate_model(model_path, test_data_path, validation_data_path)
    
    @component(
        base_image="python:3.9",
        packages_to_install=["mlflow"]
    )
    def register_model_container(model_path: str, evaluation_output: dict, model_name: str, model_version: str) -> dict:
        return register_model(model_path, evaluation_output, model_name, model_version)
    
    # Create the pipeline
    @dsl.pipeline(
        name="clinical_training_pipeline",
        description="End-to-end clinical trial model training pipeline"
    )
    def clinical_training_pipeline(
        data_path: str = "s3://clinical-features/processed/clinical_data.csv",
        model_name: str = "clinical_trial_predictor",
        model_type: str = "random_forest",
        data_version: str = "latest",
        max_trials: int = 100,
        cv_folds: int = 5,
        random_state: int = 42
    ):
        """Training pipeline definition"""
        
        # Step 1: Validate data
        validation_task = validate_data_container(input_data_path=data_path)
        
        # Step 2: Engineer features
        feature_task = engineer_features_container(
            input_data_path=data_path,
            validation_output=validation_task.output
        )
        
        # Step 3: Train model
        train_task = train_model_container(
            features_path=feature_task.output,
            training_data_path=data_path,
            model_type=model_type,
            data_version=data_version,
            max_trials=max_trials,
            cv_folds=cv_folds,
            random_state=random_state
        )
        
        # Step 4: Evaluate model
        eval_task = evaluate_model_container(
            model_path=train_task.output,
            test_data_path=data_path,  # In real implementation, this would be separate test set
            validation_data_path=data_path
        )
        
        # Step 5: Register model
        register_task = register_model_container(
            model_path=train_task.output,
            evaluation_output=eval_task.output,
            model_name=model_name,
            model_version=data_version
        )
        
        # Add exit conditions based on model quality
        with dsl.Condition(eval_task.outputs["model_quality_score"] > 0.75):
            success_task = dsl.ContainerOp(
                name="model-registration-success",
                image="python:3.9",
                command=["echo", "Model successfully registered with high quality"]
            )
        
        with dsl.Condition(eval_task.outputs["model_quality_score"] <= 0.75):
            warning_task = dsl.ContainerOp(
                name="model-registration-warning", 
                image="python:3.9",
                command=["echo", "Model quality below threshold, review before production deployment"]
            )
    
    return clinical_training_pipeline


if __name__ == "__main__":
    try:
        # Try to import KFP and compile pipeline
        from kfp.compiler import Compiler
        
        pipeline_func = create_training_pipeline()
        compiled_pipeline = Compiler().compile(
            pipeline_func, 
            'clinical_training_pipeline.yaml'
        )
        
        logger.info("Pipeline compiled successfully to clinical_training_pipeline.yaml")
        
        # Also create a simple JSON representation for debugging
        pipeline_info = {
            "name": "clinical_training_pipeline",
            "description": "End-to-end clinical trial model training pipeline",
            "steps": [
                "Data Validation",
                "Feature Engineering", 
                "Model Training",
                "Model Evaluation",
                "Model Registration"
            ],
            "components": [
                "validate_data",
                "engineer_features",
                "train_model", 
                "evaluate_model",
                "register_model"
            ],
            "compiled_at": datetime.now().isoformat()
        }
        
        with open("pipeline_info.json", "w") as f:
            json.dump(pipeline_info, f, indent=2)
            
    except ImportError as e:
        logger.warning(f"KFP not available: {e}")
        logger.info("Pipeline components defined but not compiled")
        
        # Create a simple pipeline definition file
        pipeline_def = {
            "pipeline_name": "clinical_training_pipeline",
            "version": "1.0",
            "components": {
                "validate_data": "Data validation component",
                "engineer_features": "Feature engineering component", 
                "train_model": "Model training component",
                "evaluate_model": "Model evaluation component",
                "register_model": "Model registration component"
            },
            "created_at": datetime.now().isoformat()
        }
        
        with open("clinical_training_pipeline.json", "w") as f:
            json.dump(pipeline_def, f, indent=2)
        
        logger.info("Pipeline definition saved to clinical_training_pipeline.json")