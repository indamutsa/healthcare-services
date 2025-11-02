"""
Kubeflow Pipeline Component: Feature Engineering
Transforms clinical trial records into model-ready features while persisting
the engineered result for downstream consumers.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, NamedTuple, Optional

import numpy as np
import pandas as pd

from .data_validation import _create_synthetic_dataset, _load_dataset


FeatureOutputs = NamedTuple(
    "FeatureOutputs",
    [
        ("features_path", str),
        ("feature_count", int),
        ("feature_summary_path", str),
    ],
)


def _resolve_output_path(path: str, default_filename: str) -> Path:
    output = Path(path)
    if output.suffix:
        output.parent.mkdir(parents=True, exist_ok=True)
        return output
    if output.exists() and output.is_file():
        return output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    return output / default_filename


def _apply_feature_logic(df: pd.DataFrame, feature_config_path: Optional[str]) -> pd.DataFrame:
    data = df.copy()

    numeric_cols = data.select_dtypes(include=[np.number]).columns.tolist()
    if "adverse_event" not in data.columns:
        data["adverse_event"] = (data[numeric_cols].sum(axis=1) > data[numeric_cols].sum().mean()).astype(int)

    data["bp_pulse_pressure"] = data.get("blood_pressure_systolic", 0) - data.get(
        "blood_pressure_diastolic", 0
    )
    data["mean_arterial_pressure"] = data.get("blood_pressure_diastolic", 0) + (
        1.0 / 3.0 * data.get("bp_pulse_pressure", 0)
    )
    data["cardiac_stress_index"] = data.get("heart_rate", 0) * data.get("bp_pulse_pressure", 0)
    data["bmi_normalized"] = (data.get("bmi", 0) - data.get("bmi", 0).mean()) / (
        data.get("bmi", 0).std(ddof=0) or 1
    )
    data["age_bucket"] = pd.cut(
        data.get("age", pd.Series([0])), bins=[0, 30, 45, 60, 75, 120], labels=False, include_lowest=True
    )

    if feature_config_path and Path(feature_config_path).exists():
        try:
            config = pd.read_json(feature_config_path, typ="series").to_dict()
            scale = float(config.get("lab_scale", 1.0))
            data["lab_zscore_scaled"] = data.get("lab_zscore", 0) * scale
        except ValueError:
            pass

    data = data.fillna(0)
    return data


def _summarize_features(df: pd.DataFrame, destination: Path) -> str:
    summary = {
        "row_count": int(df.shape[0]),
        "columns": df.columns.tolist(),
        "numeric_summary": json.loads(df.describe().to_json()),
    }
    destination.write_text(json.dumps(summary, indent=2))
    return str(destination)


def engineer_features(
    input_data_path: str,
    feature_config_path: str = None,
    output_features_path: str = "/tmp/features.parquet",
) -> FeatureOutputs:
    """
    Engineer features from clinical trial data

    Args:
        input_data_path: Path to input data
        feature_config_path: Path to feature configuration
        output_features_path: Path to save features

    Returns:
        Tuple of (features_path, feature_count, feature_summary_path)
    """
    source = Path(input_data_path) if input_data_path else Path()
    if source.exists():
        df = _load_dataset(source)
    else:
        df = _create_synthetic_dataset(record_count=2500)

    features = _apply_feature_logic(df, feature_config_path)

    features_path = _resolve_output_path(output_features_path, default_filename="features.parquet")
    features.to_parquet(features_path, index=False)

    summary_path = features_path.with_suffix(".summary.json")
    feature_summary_path = _summarize_features(features, summary_path)

    feature_count = int(features.shape[1] - 1)  # minus target column

    print(f"Engineered features written to {features_path} ({feature_count} columns)")
    return FeatureOutputs(str(features_path), feature_count, feature_summary_path)


if __name__ == "__main__":
    result = engineer_features(
        input_data_path="/data/clinical_data.parquet"
    )
    print(f"Feature engineering complete: {result}")
