"""Point-in-time lab joins, windowed counts and online-store update rules."""

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
FEATURES_DIR = REPO_ROOT / "applications" / "feature-engineering" / "features"
S3_HELPER = REPO_ROOT / "applications" / "spark-processor" / "utils" / "s3_helper.py"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pit = _load("feature_point_in_time", FEATURES_DIR / "point_in_time.py")
online = _load("feature_online_update", FEATURES_DIR / "online_update.py")
s3_helper = _load("spark_s3_helper", S3_HELPER)


def vitals(*stamps, patient="p1"):
    return pd.DataFrame({
        "patient_id": [patient] * len(stamps),
        "timestamp": pd.to_datetime(list(stamps)),
    })


def labs(*pairs, patient="p1"):
    return pd.DataFrame({
        "patient_id": [patient] * len(pairs),
        "timestamp": pd.to_datetime([stamp for stamp, _ in pairs]),
        "value": [value for _, value in pairs],
    })


def test_lab_value_is_the_latest_one_visible_at_the_row_time():
    result = pit.point_in_time_latest(
        vitals("2025-01-10 10:00"),
        labs(("2025-01-10 09:00", 5.0), ("2025-01-10 11:00", 9.0)),
        "value",
    )
    assert result["value"].tolist() == [5.0]
    assert result["value_days_since"].iloc[0] == pytest.approx(1 / 24)


def test_earlier_vitals_row_does_not_see_a_later_lab():
    rows = vitals("2025-01-10 08:00", "2025-01-10 12:00")
    result = pit.point_in_time_latest(rows, labs(("2025-01-10 10:00", 7.0)), "value")
    assert pd.isna(result["value"].iloc[0])
    assert result["value"].iloc[1] == 7.0


def test_lab_at_exactly_the_row_time_is_visible():
    result = pit.point_in_time_latest(
        vitals("2025-01-10 10:00"), labs(("2025-01-10 10:00", 3.0)), "value"
    )
    assert result["value"].tolist() == [3.0]
    assert result["value_days_since"].tolist() == [0.0]


def test_appending_a_future_observation_leaves_historical_features_unchanged():
    rows = vitals("2025-01-10 08:00", "2025-01-10 12:00")
    base = labs(("2025-01-10 06:00", 1.0), ("2025-01-10 09:00", 2.0))
    future = pd.concat([base, labs(("2025-01-11 03:00", 99.0))], ignore_index=True)

    before = pit.point_in_time_latest(rows, base, "value")
    after = pit.point_in_time_latest(rows, future, "value")

    pd.testing.assert_frame_equal(before, after)


def test_recency_is_measured_from_the_row_not_from_the_run_date():
    lab = labs(("2025-01-01 00:00", 4.0))
    early = pit.point_in_time_latest(vitals("2025-01-02 00:00"), lab, "value")
    late = pit.point_in_time_latest(vitals("2025-01-05 00:00"), lab, "value")
    assert early["value_days_since"].tolist() == [1.0]
    assert late["value_days_since"].tolist() == [4.0]


def test_labs_do_not_cross_patients():
    rows = pd.concat([vitals("2025-01-10 10:00", patient="p1"),
                      vitals("2025-01-10 10:00", patient="p2")], ignore_index=True)
    observations = labs(("2025-01-10 09:00", 5.0), patient="p2")
    result = pit.point_in_time_latest(rows, observations, "value")
    assert pd.isna(result["value"].iloc[0])
    assert result["value"].iloc[1] == 5.0


def test_windowed_count_includes_the_row_time_and_excludes_the_window_start():
    rows = vitals("2025-01-10 12:00")
    observations = pd.DataFrame({
        "patient_id": ["p1"] * 4,
        "timestamp": pd.to_datetime([
            "2025-01-09 12:00",   # exactly t - 24h: outside
            "2025-01-09 12:01",   # inside
            "2025-01-10 12:00",   # exactly t: inside
            "2025-01-10 12:01",   # future: outside
        ]),
    })
    assert pit.windowed_count(rows, observations, 24).tolist() == [2]


def test_stale_online_write_is_rejected_and_equal_timestamp_is_idempotent():
    assert online.is_stale(2_000, 1_000) is True
    assert online.is_stale(1_000, 1_000) is False
    assert online.is_stale(1_000, 2_000) is False
    assert online.is_stale(None, 1_000) is False


def test_online_script_compares_the_stored_timestamp_field():
    assert online.UPDATED_AT_MS_FIELD in online.UPDATE_IF_NEWER_LUA
    assert "HGET" in online.UPDATE_IF_NEWER_LUA


def test_epoch_milliseconds_read_naive_values_as_utc():
    assert online.to_epoch_ms(datetime(1970, 1, 1, 0, 0, 1)) == 1000
    assert online.to_epoch_ms(datetime(1970, 1, 1, 0, 0, 1, tzinfo=timezone.utc)) == 1000


def test_latest_per_patient_is_deterministic_and_ignores_input_order():
    frame = pd.DataFrame({
        "patient_id": ["a", "a", "b", "b", "b"],
        "timestamp": pd.to_datetime([
            "2025-01-01 10:00", "2025-01-01 12:00",
            "2025-01-02 09:00", "2025-01-02 09:00", None,
        ]),
        "hash": ["x", "y", "k1", "k2", "z"],
    })
    first = online.latest_per_patient(frame, tie_break_cols=["hash"])
    second = online.latest_per_patient(frame.iloc[::-1], tie_break_cols=["hash"])

    assert first.set_index("patient_id")["hash"].to_dict() == {"a": "y", "b": "k2"}
    pd.testing.assert_frame_equal(first, second)


def test_silver_hours_use_separate_partition_paths():
    first = s3_helper.build_s3_path("bucket", "processed/lab_results", "2025-01-10", "05")
    second = s3_helper.build_s3_path("bucket", "processed/lab_results", "2025-01-10", "06")
    assert first == "s3a://bucket/processed/lab_results/date=2025-01-10/hour=05/"
    assert first != second
