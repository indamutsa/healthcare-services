"""Schema validation and positive-class probability output of the registered artifact."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
MODULE_PATH = REPO_ROOT / "applications" / "ml-training" / "clinical_artifact" / "probability.py"


def _load():
    spec = importlib.util.spec_from_file_location("artifact_probability", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


probability = _load()


class FakeEstimator:
    """Stands in for a fitted pipeline: fixed probabilities and a classes_ order."""

    def __init__(self, proba, classes=(0, 1)):
        self._proba = np.asarray(proba, dtype="float64")
        self.classes_ = np.asarray(classes)

    def predict_proba(self, features):
        return self._proba


def test_positive_class_column_is_chosen_by_classes_not_position():
    proba = [[0.9, 0.1], [0.2, 0.8]]
    assert probability.positive_class_probability(FakeEstimator(proba, (0, 1)), None).tolist() == [0.1, 0.8]
    # With classes ordered (1, 0) the positive class sits in column 0.
    assert probability.positive_class_probability(FakeEstimator(proba, (1, 0)), None).tolist() == [0.9, 0.2]


def test_output_is_a_1d_float_array():
    out = probability.positive_class_probability(FakeEstimator([[0.5, 0.5]]), None)
    assert out.ndim == 1 and out.dtype == np.float64


def test_class_labels_are_never_returned_as_probabilities():
    class LabelOnly:
        classes_ = np.asarray([0, 1])

        def predict_proba(self, features):
            return np.asarray([0, 1, 1])  # labels, one-dimensional

    with pytest.raises(ValueError, match="2-D"):
        probability.positive_class_probability(LabelOnly(), None)


def test_probabilities_outside_the_unit_interval_are_rejected():
    with pytest.raises(ValueError, match="outside"):
        probability.positive_class_probability(FakeEstimator([[0.0, 1.2]]), None)
    with pytest.raises(ValueError, match="outside"):
        probability.positive_class_probability(FakeEstimator([[np.nan, np.nan]]), None)


def test_missing_positive_class_is_an_error():
    with pytest.raises(ValueError, match="not in estimator classes"):
        probability.positive_class_probability(FakeEstimator([[1.0, 0.0]], classes=(2, 3)), None)


# --- schema validation ---------------------------------------------------------------

NAMES = ["heart_rate", "spo2"]


def test_columns_are_reordered_to_training_order_and_extras_ignored():
    frame = pd.DataFrame({"spo2": [97], "patient_hint": ["x"], "heart_rate": [80]})
    out = probability.validate_schema(frame, NAMES)
    assert list(out.columns) == NAMES
    assert out.dtypes.eq("float64").all()
    assert out.iloc[0].tolist() == [80.0, 97.0]


def test_missing_columns_fail_the_whole_request():
    with pytest.raises(ValueError, match="spo2"):
        probability.validate_schema(pd.DataFrame({"heart_rate": [80]}), NAMES)


def test_non_numeric_values_fail():
    with pytest.raises(ValueError, match="Non-numeric"):
        probability.validate_schema(pd.DataFrame({"heart_rate": ["high"], "spo2": [97]}), NAMES)


def test_nan_is_kept_for_the_fitted_imputer():
    out = probability.validate_schema(pd.DataFrame({"heart_rate": [np.nan], "spo2": [97]}), NAMES)
    assert np.isnan(out["heart_rate"].iloc[0])
