"""
Kubeflow Pipeline Component: Model Training
Trains clinical trial prediction models and persists the fitted estimator with
evaluation metrics for downstream registration.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, NamedTuple, Optional, Tuple

import joblib
import logging
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier


from .feature_engineering import engineer_features


TrainingOutputs = NamedTuple(
    "TrainingOutputs",
    [
        ("model_path", str),
        ("metrics_path", str),
        ("metrics", Dict[str, float]),
        ("feature_importances_path", str),
        ("preprocessor_path", str),
        ("training_features_path", str),
    ],
)

SUPPORTED_MODELS = {
    "random_forest": RandomForestClassifier,
    "gradient_boosting": GradientBoostingClassifier,
}


def _load_features(
    path: str,
    feature_config_path: Optional[str],
    allow_creation: bool = True,
) -> Tuple[pd.DataFrame, Path]:
    feature_file = Path(path) if path else None

    if feature_file and feature_file.exists():
        return pd.read_parquet(feature_file), feature_file

    if not allow_creation:
        raise FileNotFoundError(f"Feature file not found at {path}")

    outputs = engineer_features(
        input_data_path="",
        feature_config_path=feature_config_path,
        output_features_path=str(feature_file or Path("/tmp/engineered_features.parquet")),
    )
    feature_file = Path(outputs.features_path)
    return pd.read_parquet(feature_file), feature_file


def _select_model(model_type: str, hyperparameters: Optional[dict]) -> object:
    model_cls = SUPPORTED_MODELS.get(model_type, RandomForestClassifier)
    params = hyperparameters or {}
    if model_cls is RandomForestClassifier and "n_estimators" not in params:
        params["n_estimators"] = 200
        params["max_depth"] = 6
        params["random_state"] = 42
    if model_cls is GradientBoostingClassifier and "random_state" not in params:
        params["random_state"] = 42
    return model_cls(**params)


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1_score": float(f1_score(y_true, y_pred, zero_division=0)),
    }


def _persist_metrics(metrics: Dict[str, float], destination: Path) -> str:
    destination.write_text(json.dumps(metrics, indent=2))
    return str(destination)


def _persist_feature_importances(model: object, feature_names, destination: Path) -> str:
    if hasattr(model, "feature_importances_"):
        payload = sorted(
            [
                {"feature": name, "importance": float(score)}
                for name, score in zip(feature_names, model.feature_importances_)
            ],
            key=lambda item: item["importance"],
            reverse=True,
        )
    else:
        payload = [{"feature": name, "importance": None} for name in feature_names]

    destination.write_text(json.dumps(payload, indent=2))
    return str(destination)


def train_model(
    training_data_path: str,
    validation_data_path: str,
    model_type: str = "random_forest",
    hyperparameters: dict = None,
    output_model_path: str = "/tmp/model.joblib",
) -> TrainingOutputs:
    """
    Train a machine learning model for clinical trial prediction

    Args:
        training_data_path: Path to training data
        validation_data_path: Path to validation data (used if available)
        model_type: Type of model to train
        hyperparameters: Model hyperparameters
        output_model_path: Path to save trained model

    Returns:
        Tuple of (model_path, metrics_path, metrics, feature_importances_path)
    """
    training_df, training_features_file = _load_features(training_data_path, feature_config_path=None)

    if "adverse_event" not in training_df.columns:
        raise ValueError("Expected target column 'adverse_event' in training data.")

    validation_df = None
    validation_features_file: Optional[Path] = None
    if validation_data_path:
        try:
            validation_df, validation_features_file = _load_features(
                validation_data_path,
                feature_config_path=None,
                allow_creation=False,
            )
        except FileNotFoundError:
            logging.warning(
                "Validation dataset not found at %s; defaulting to internal split.",
                validation_data_path,
            )
        else:
            if "adverse_event" not in validation_df.columns:
                raise ValueError("Expected target column 'adverse_event' in validation data.")

    target = training_df["adverse_event"].astype(int)
    features = training_df.drop(columns=["adverse_event"])

    categorical_cols = features.select_dtypes(include=["object", "category"]).columns.tolist()
    numeric_cols = features.select_dtypes(include=[np.number]).columns.tolist()

    preprocessor = ColumnTransformer(
        transformers=[
            ("numeric", StandardScaler(), numeric_cols),
            ("categorical", OneHotEncoder(handle_unknown="ignore"), categorical_cols),
        ],
        remainder="drop",
    )

    estimator = _select_model(model_type, hyperparameters)
    pipeline = Pipeline(
        steps=[
            ("preprocess", preprocessor),
            ("model", estimator),
        ]
    )

    if validation_df is not None:
        X_train = features
        y_train = target
        validation_target = validation_df["adverse_event"].astype(int)
        validation_features = validation_df.drop(columns=["adverse_event"])
        pipeline.fit(X_train, y_train)
        predictions = pipeline.predict(validation_features)
        metrics = _compute_metrics(validation_target, predictions)
    else:
        X_train, X_test, y_train, y_test = train_test_split(
            features, target, test_size=0.2, stratify=target, random_state=42
        )
        pipeline.fit(X_train, y_train)
        predictions = pipeline.predict(X_test)
        metrics = _compute_metrics(y_test, predictions)

    model_path = Path(output_model_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, model_path)

    metrics_path = model_path.with_suffix(".metrics.json")
    _persist_metrics(metrics, metrics_path)

    feature_names = list(features.columns)
    feature_importances_path = model_path.with_suffix(".feature_importances.json")
    _persist_feature_importances(pipeline.named_steps["model"], feature_names, feature_importances_path)

    preprocessor_path = model_path.with_suffix(".preprocessor.joblib")
    joblib.dump(pipeline.named_steps["preprocess"], preprocessor_path)

    print(f"Model trained successfully → {model_path} metrics={metrics}")

    return TrainingOutputs(
        str(model_path),
        str(metrics_path),
        metrics,
        str(feature_importances_path),
        str(preprocessor_path),
        str(training_features_file),
    )


if __name__ == "__main__":
    result = train_model(
        training_data_path="/data/train.parquet",
        validation_data_path="/data/val.parquet",
        model_type="random_forest",
    )
    print(f"Training complete: {result}")
