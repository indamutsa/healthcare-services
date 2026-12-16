"""Dataset checks and registration gates for ml-training (no Spark, no MLflow)."""

import importlib.util
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
TRAINING_DIR = REPO_ROOT / "applications" / "ml-training"


def _load(name, relative):
    spec = importlib.util.spec_from_file_location(name, TRAINING_DIR / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checks = _load("training_dataset_checks", "utils/dataset_checks.py")
gates = _load("training_gates", "training/gates.py")


# --- explicit date range -------------------------------------------------------------

def test_date_range_is_parsed_inclusive():
    assert checks.parse_date_range("2025-01-01", "2025-01-31") == (date(2025, 1, 1), date(2025, 1, 31))


@pytest.mark.parametrize("start,end", [("", "2025-01-31"), ("2025-01-01", None), ("", "")])
def test_missing_date_range_fails_early(start, end):
    with pytest.raises(ValueError, match="explicit training date range"):
        checks.parse_date_range(start, end)


def test_malformed_and_reversed_ranges_fail():
    with pytest.raises(ValueError):
        checks.parse_date_range("01/01/2025", "2025-01-31")
    with pytest.raises(ValueError):
        checks.parse_date_range("2025-02-01", "2025-01-31")


# --- empty and single-class data -----------------------------------------------------

def test_empty_and_single_class_targets_fail_with_counts():
    with pytest.raises(ValueError, match="0 rows"):
        checks.validate_target(pd.Series([], dtype=int), "train split")
    with pytest.raises(ValueError, match="single class"):
        checks.validate_target(pd.Series([0, 0, 0]), "validation split")


def test_non_binary_labels_fail():
    with pytest.raises(ValueError, match="0 or 1"):
        checks.validate_target(pd.Series([0, 1, 2]), "train split")


def test_validate_splits_names_the_failing_split():
    good = pd.Series([0, 1, 0, 1])
    with pytest.raises(ValueError, match="test split"):
        checks.validate_splits(good, good, pd.Series([1, 1]))
    checks.validate_splits(good, good, good)


def test_class_counts():
    assert checks.class_counts(pd.Series([1, 0, 0, 0])) == {0: 3, 1: 1}


def test_rows_with_open_follow_up_are_dropped_not_treated_as_negative():
    frame = pd.DataFrame({"adverse_event_24h": [1.0, np.nan, 0.0], "x": [1, 2, 3]})
    labelled = checks.drop_open_follow_up(frame, "adverse_event_24h")
    assert labelled["x"].tolist() == [1, 3]


# --- temporal split with embargo -----------------------------------------------------

def _hourly(n, step_hours=12, index=None):
    stamps = pd.Series(pd.date_range("2025-01-01", periods=n, freq=pd.Timedelta(hours=step_hours)))
    if index is not None:
        stamps.index = index
    return stamps


def test_split_is_ordered_by_time_without_embargo():
    train, val, test = checks.temporal_split_positions(_hourly(8), 0.5, 0.25)
    assert list(train) == [0, 1, 2, 3] and list(val) == [4, 5] and list(test) == [6, 7]


def test_embargo_drops_rows_whose_label_window_reaches_the_next_split():
    train, val, test = checks.temporal_split_positions(_hourly(8), 0.5, 0.25, embargo_hours=24)
    # Validation starts at hour 48, so training keeps rows up to hour 24; test starts at 72.
    assert list(train) == [0, 1, 2]
    assert list(val) == [4]
    assert list(test) == [6, 7]


def test_split_ignores_input_order_and_uses_index_labels():
    stamps = _hourly(8, index=[10, 11, 12, 13, 14, 15, 16, 17]).sample(frac=1, random_state=3)
    train, val, test = checks.temporal_split_positions(stamps, 0.5, 0.25, embargo_hours=24)
    assert sorted(train) == [10, 11, 12] and sorted(val) == [14] and sorted(test) == [16, 17]


def test_split_ratios_must_leave_a_test_share():
    with pytest.raises(ValueError):
        checks.temporal_split_positions(_hourly(8), 0.8, 0.2)


# --- precision at recall and gates ---------------------------------------------------

def test_precision_at_recall_picks_the_best_threshold_reaching_the_recall():
    y = [1, 0, 1, 0]
    score = [0.9, 0.8, 0.7, 0.1]
    assert gates.precision_at_recall(y, score, 0.5) == pytest.approx(1.0)
    assert gates.precision_at_recall(y, score, 1.0) == pytest.approx(2 / 3)


def test_tied_scores_are_evaluated_together():
    # One threshold covers both rows, so precision is 0.5, not 1.0.
    assert gates.precision_at_recall([1, 0], [0.5, 0.5], 1.0) == pytest.approx(0.5)


def test_precision_at_recall_needs_a_positive_row():
    with pytest.raises(ValueError):
        gates.precision_at_recall([0, 0], [0.1, 0.2], 0.8)


def test_gate_failures_list_each_missed_gate():
    metrics = {"roc_auc": 0.6, "precision_at_target_recall": 0.2}
    assert len(gates.gate_failures(metrics, 0.7, 0.3)) == 2
    assert gates.gate_failures({"roc_auc": 0.7, "precision_at_target_recall": 0.3}, 0.7, 0.3) == []


def test_winner_is_the_best_auc_among_models_that_pass():
    results = {
        "logistic_regression": {"roc_auc": 0.80, "precision_at_target_recall": 0.40},
        "random_forest": {"roc_auc": 0.90, "precision_at_target_recall": 0.10},  # fails precision
        "xgboost": {"roc_auc": 0.85, "precision_at_target_recall": 0.35},
    }
    assert gates.select_winner(results, 0.7, 0.3) == "xgboost"


def test_models_marked_not_registrable_never_win():
    results = {
        "neural_network": {"roc_auc": 0.99, "precision_at_target_recall": 0.9, "registrable": False},
        "xgboost": {"roc_auc": 0.75, "precision_at_target_recall": 0.35},
    }
    assert gates.select_winner(results, 0.7, 0.3) == "xgboost"


def test_no_passing_model_raises_with_every_miss_listed():
    results = {
        "a": {"roc_auc": 0.5, "precision_at_target_recall": 0.5},
        "b": {"roc_auc": 0.9, "precision_at_target_recall": 0.1},
    }
    with pytest.raises(gates.GateFailure) as error:
        gates.select_winner(results, 0.7, 0.3)
    assert "a:" in str(error.value) and "b:" in str(error.value)


def test_only_unregistrable_models_raises():
    with pytest.raises(gates.GateFailure):
        gates.select_winner({"nn": {"roc_auc": 1.0, "registrable": False}}, 0.7, 0.3)
