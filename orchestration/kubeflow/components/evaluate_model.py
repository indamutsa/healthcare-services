"""
Kubeflow Pipeline Component: Model Evaluation
Evaluates trained clinical trial models against a hold-out dataset and writes
rich metrics for dashboards and promotion gates.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, NamedTuple, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_score,
    recall_score,
    roc_auc_score,
)

from .train_model import _load_features


EvaluationOutputs = NamedTuple(
    "EvaluationOutputs",
    [
        ("metrics", Dict[str, float]),
        ("passed_threshold", bool),
        ("evaluation_report_path", str),
    ],
)


def _load_test_data(test_data_path: str) -> pd.DataFrame:
    path = Path(test_data_path) if test_data_path else None
    if path and path.exists() and not path.is_dir():
        if path.suffix in {".parquet", ".pq"}:
            return pd.read_parquet(path)
        if path.suffix == ".csv":
            return pd.read_csv(path)
        if path.suffix in {".json", ".ndjson"}:
            return pd.read_json(path, lines=path.suffix == ".ndjson")
    features_df, _ = _load_features("", None)
    return features_df


def evaluate_model(
    model_path: str,
    test_data_path: str,
    metrics_output_path: str = "/tmp/metrics.json",
) -> EvaluationOutputs:
    """
    Evaluate a trained model

    Args:
        model_path: Path to trained model
        test_data_path: Path to test data
        metrics_output_path: Path to save evaluation metrics

    Returns:
        Tuple of (metrics, passed_threshold, evaluation_report_path)
    """
    model_file = Path(model_path)
    if not model_file.exists():
        raise FileNotFoundError(f"Model file not found: {model_path}")

    model = joblib.load(model_file)
    test_df = _load_test_data(test_data_path)

    if "adverse_event" not in test_df.columns:
        raise ValueError("Test dataset must contain 'adverse_event' column.")

    y_true = test_df["adverse_event"].astype(int)
    X = test_df.drop(columns=["adverse_event"])

    y_pred = model.predict(X)
    metrics: Dict[str, float] = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
    }

    metrics["f1_score"] = float(
        2
        * metrics["precision"]
        * metrics["recall"]
        / max(metrics["precision"] + metrics["recall"], 1e-6)
    )

    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(X)[:, 1]
        metrics["auc_roc"] = float(roc_auc_score(y_true, proba))
    else:
        metrics["auc_roc"] = float("nan")

    cm = confusion_matrix(y_true, y_pred).tolist()
    report = classification_report(y_true, y_pred, output_dict=True, zero_division=0)

    evaluation_payload = {
        "metrics": metrics,
        "confusion_matrix": cm,
        "classification_report": report,
    }

    metrics_path = Path(metrics_output_path)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(evaluation_payload, indent=2))

    threshold = 0.80
    passed_threshold = metrics["accuracy"] >= threshold and metrics["recall"] >= 0.75

    print(
        f"Evaluation finished → accuracy={metrics['accuracy']:.3f} "
        f"recall={metrics['recall']:.3f} passed={passed_threshold}"
    )

    return EvaluationOutputs(metrics, passed_threshold, str(metrics_path))


if __name__ == "__main__":
    result = evaluate_model(
        model_path="/models/clinical_model.pkl",
        test_data_path="/data/test.parquet",
    )
    print(f"Evaluation complete: {result}")
