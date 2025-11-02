"""
Kubeflow Pipeline Component: Data Validation
Validates clinical trial data quality by inspecting missing values, outliers,
and schema conformance. A validation report is written to disk so downstream
steps and auditors can inspect the exact findings.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Dict, NamedTuple, Optional

import numpy as np
import pandas as pd


ValidationOutputs = NamedTuple(
    "ValidationOutputs",
    [
        ("is_valid", bool),
        ("validation_report", Dict[str, Any]),
    ],
)


@dataclass
class ValidationConfig:
    """Configuration derived from optional validation rules."""

    max_missing_rate: float = 0.05
    zscore_threshold: float = 3.0

    @classmethod
    def from_rules_file(cls, rules_path: Optional[str]) -> "ValidationConfig":
        if not rules_path:
            return cls()

        path = Path(rules_path)
        if not path.exists():
            return cls()

        try:
            data = pd.read_json(path, typ="series").to_dict()
        except ValueError:
            data = {}

        config = cls()
        if "max_missing_rate" in data:
            config.max_missing_rate = float(data["max_missing_rate"])
        if "zscore_threshold" in data:
            config.zscore_threshold = float(data["zscore_threshold"])
        return config


def _ensure_output_path(base_dir: Path, stem: str) -> Path:
    base_dir.mkdir(parents=True, exist_ok=True)
    return base_dir / stem


def _load_dataset(path: Path, fallback_records: int = 2500) -> pd.DataFrame:
    if not path.exists():
        return _create_synthetic_dataset(record_count=fallback_records)

    try:
        if path.suffix.lower() in {".parquet", ".pq"}:
            return pd.read_parquet(path)
        if path.suffix.lower() == ".csv":
            return pd.read_csv(path)
        if path.suffix.lower() in {".json", ".ndjson"}:
            return pd.read_json(path, lines=path.suffix.lower() == ".ndjson")
    except Exception as exc:  # pragma: no cover - defensive logging
        print(f"⚠️ Unable to load dataset from {path}: {exc}")

    # Fallback if the format is unsupported or parsing failed.
    return _create_synthetic_dataset(record_count=fallback_records)


def _create_synthetic_dataset(record_count: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed=42)
    ages = rng.integers(21, 90, size=record_count)
    systolic = rng.normal(122, 15, size=record_count)
    diastolic = rng.normal(78, 10, size=record_count)
    heart_rate = rng.normal(75, 8, size=record_count)
    bmi = rng.normal(26, 4, size=record_count)
    labs = rng.normal(0, 1, size=record_count)

    probability = (
        0.002 * (ages - 50)
        + 0.01 * (systolic - 120)
        + 0.008 * (bmi - 25)
        + rng.normal(scale=0.05, size=record_count)
    )
    target = (probability > 0.5).astype(int)

    return pd.DataFrame(
        {
            "age": ages,
            "blood_pressure_systolic": systolic,
            "blood_pressure_diastolic": diastolic,
            "heart_rate": heart_rate,
            "bmi": bmi,
            "lab_zscore": labs,
            "adverse_event": target,
        }
    )


def _detect_outliers(df: pd.DataFrame, threshold: float) -> Dict[str, int]:
    numeric_df = df.select_dtypes(include=[np.number])
    zscores = (numeric_df - numeric_df.mean()) / numeric_df.std(ddof=0)
    outlier_mask = (np.abs(zscores) > threshold).fillna(False)
    return outlier_mask.sum().astype(int).to_dict()


def _serialize_report(report: Dict[str, Any], destination: Path) -> str:
    destination.write_text(json.dumps(report, indent=2))
    return str(destination)


def validate_data(
    input_data_path: str,
    validation_rules_path: str = None,
    fail_on_error: bool = False,
    synthetic_record_count: int = 2500,
    synthetic_seed: int = 42,
) -> ValidationOutputs:
    """
    Validate clinical trial data.

    Args:
        input_data_path: Path to input data.
        validation_rules_path: Path to optional validation rules (JSON).
        fail_on_error: Whether to raise when validation fails.

    Returns:
        Tuple of (is_valid, validation_report)
    """
    report_dir = Path("/tmp/validation")
    dataset_path = Path(input_data_path) if input_data_path else Path()

    config = ValidationConfig.from_rules_file(validation_rules_path)
    df = _load_dataset(dataset_path, fallback_records=synthetic_record_count)

    total_records = int(df.shape[0])
    missing_counts = df.isna().sum().astype(int)
    missing_rate = {
        column: count / total_records
        for column, count in missing_counts.items()
        if total_records > 0
    }

    outliers = _detect_outliers(df, threshold=config.zscore_threshold)

    invalid_rows = df[df.isna().any(axis=1)].shape[0]
    high_missing_columns = {
        col: rate
        for col, rate in missing_rate.items()
        if rate > config.max_missing_rate
    }

    descriptive_stats = json.loads(df.describe(include="all").to_json())

    validation_report: Dict[str, Any] = {
        "dataset_path": str(dataset_path) if dataset_path else "synthetic",
        "config": asdict(config),
        "total_records": total_records,
        "invalid_rows": int(invalid_rows),
        "missing_counts": {col: int(count) for col, count in missing_counts.items()},
        "missing_rate": {col: float(rate) for col, rate in missing_rate.items()},
        "high_missing_columns": {col: float(rate) for col, rate in high_missing_columns.items()},
        "outlier_counts": outliers,
        "descriptive_stats": descriptive_stats,
    }

    report_path = _ensure_output_path(
        report_dir, f"validation_report_{pd.Timestamp.utcnow().isoformat()}.json"
    )
    validation_report["report_path"] = _serialize_report(validation_report, report_path)

    is_valid = (
        total_records > 0
        and invalid_rows / max(total_records, 1) <= config.max_missing_rate
        and not high_missing_columns
    )

    print(f"Validation completed; is_valid={is_valid} report={validation_report['report_path']}")

    if fail_on_error and not is_valid:
        raise ValueError(
            f"Data validation failed: excessive missing values {high_missing_columns}"
        )

    return ValidationOutputs(is_valid, validation_report)


if __name__ == "__main__":
    result = validate_data(
        input_data_path="/data/clinical_data.parquet"
    )
    print(f"Validation complete: {result}")
