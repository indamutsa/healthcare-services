"""Serving cache keys, cached-score handling and probability checks (no Redis, no MLflow)."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
MODULE_PATH = REPO_ROOT / "applications" / "model-serving" / "scoring.py"


def _load():
    spec = importlib.util.spec_from_file_location("serving_scoring", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scoring = _load()

FEATURES = {"heart_rate": 80.0, "spo2": 97.0}


# --- cache keys ----------------------------------------------------------------------

def test_key_changes_with_the_model_version():
    v1 = scoring.cache_key("adverse-event", "1", FEATURES)
    v2 = scoring.cache_key("adverse-event", "2", FEATURES)
    assert v1 != v2


def test_key_changes_with_the_model_name_and_feature_values():
    base = scoring.cache_key("adverse-event", "1", FEATURES)
    assert base != scoring.cache_key("other-model", "1", FEATURES)
    assert base != scoring.cache_key("adverse-event", "1", {**FEATURES, "spo2": 96.0})


def test_key_does_not_depend_on_feature_order():
    reordered = {"spo2": 97.0, "heart_rate": 80.0}
    assert scoring.cache_key("m", "1", FEATURES) == scoring.cache_key("m", "1", reordered)


def test_extra_request_fields_do_not_split_the_cache_when_model_features_are_known():
    names = ["heart_rate", "spo2"]
    with_extra = {**FEATURES, "unused_note": 1.0}
    assert scoring.cache_key("m", "1", FEATURES, names) == scoring.cache_key("m", "1", with_extra, names)


def test_key_contains_no_patient_text():
    key = scoring.cache_key("m", "1", FEATURES)
    assert key.startswith(scoring.CACHE_KEY_PREFIX)
    assert "patient" not in key


def test_missing_features_are_reported_in_training_order():
    assert scoring.missing_features(["a", "b", "c"], {"b": 1.0}) == ["a", "c"]
    assert scoring.missing_features(None, {}) == []


# --- score encoding ------------------------------------------------------------------

def test_score_round_trips_through_the_cache():
    assert scoring.decode_score(scoring.encode_score(0.123456789)) == 0.123456789
    assert scoring.decode_score(scoring.encode_score(0.123456789).encode()) == 0.123456789


@pytest.mark.parametrize("raw", [None, b"", b"abc", "nan", "inf", "1.5", "-0.1", b"\xff\xfe"])
def test_unusable_cache_entries_are_misses(raw):
    assert scoring.decode_score(raw) is None


def test_a_cached_record_dict_from_the_old_format_is_a_miss():
    assert scoring.decode_score(b'{"version": "1", "result": {"patient_id": "p1"}}') is None


# --- identical features, different patients -------------------------------------------

class FakeRedis:
    def __init__(self):
        self.data = {}


def score_request(cache, model_version, records, model):
    """Mirrors Predictor.predict with a dict as the cache."""
    keys = [scoring.cache_key("m", model_version, r["features"]) for r in records]
    cached = [scoring.decode_score(cache.data.get(k)) for k in keys]
    hits, misses = scoring.plan_scoring(cached)
    scores = dict(hits)
    for position in misses:
        scores[position] = model(records[position]["features"])
        cache.data[keys[position]] = scoring.encode_score(scores[position])
    return [
        scoring.build_result_fields(r["patient_id"], r.get("metadata"), scores[i], 0.5)
        for i, r in enumerate(records)
    ], len(hits)


def test_identical_features_with_different_patients_keep_their_own_identity():
    cache = FakeRedis()
    model = lambda features: 0.7  # noqa: E731
    first = {"patient_id": "patient-A", "features": FEATURES, "metadata": {"ward": "north"}}
    second = {"patient_id": "patient-B", "features": FEATURES, "metadata": {"ward": "south"}}

    results_a, hits_a = score_request(cache, "1", [first], model)
    results_b, hits_b = score_request(cache, "1", [second], model)

    assert hits_a == 0 and hits_b == 1  # the second request is served from cache
    assert results_b[0]["patient_id"] == "patient-B"
    assert results_b[0]["metadata"] == {"ward": "south"}
    assert results_a[0]["patient_id"] == "patient-A"
    assert results_b[0]["probability"] == results_a[0]["probability"] == 0.7


def test_cache_holds_only_the_score():
    cache = FakeRedis()
    score_request(cache, "1", [{"patient_id": "patient-A", "features": FEATURES, "metadata": {"k": "v"}}],
                  lambda features: 0.25)
    (stored,) = cache.data.values()
    assert stored == "0.25"
    assert "patient-A" not in stored


def test_a_new_model_version_does_not_read_the_old_score():
    cache = FakeRedis()
    record = {"patient_id": "p", "features": FEATURES}
    score_request(cache, "1", [record], lambda features: 0.2)
    results, hits = score_request(cache, "2", [record], lambda features: 0.9)
    assert hits == 0
    assert results[0]["probability"] == 0.9


def test_plan_scoring_splits_hits_from_misses():
    hits, misses = scoring.plan_scoring([0.1, None, 0.3, None])
    assert hits == {0: 0.1, 2: 0.3} and misses == [1, 3]


# --- result fields -------------------------------------------------------------------

def test_threshold_decides_the_class_at_the_boundary():
    at = scoring.build_result_fields("p", None, 0.5, 0.5)
    below = scoring.build_result_fields("p", None, 0.4999, 0.5)
    assert at["predicted_class"] == 1 and below["predicted_class"] == 0


# --- probability wrapper on the serving side ------------------------------------------

def test_float_probabilities_pass_through_as_a_1d_array():
    out = scoring.coerce_probabilities(np.asarray([0.1, 0.9], dtype="float32"), 2)
    assert out.dtype == np.float64 and out.tolist() == pytest.approx([0.1, 0.9])


def test_column_vector_output_is_flattened():
    assert scoring.coerce_probabilities(np.asarray([[0.2], [0.3]]), 2).shape == (2,)


@pytest.mark.parametrize("labels", [np.asarray([0, 1, 1]), np.asarray([True, False, True])])
def test_integer_or_boolean_labels_are_not_accepted_as_probabilities(labels):
    with pytest.raises(ValueError, match="dtype"):
        scoring.coerce_probabilities(labels, 3)


def test_two_column_class_probabilities_are_rejected():
    with pytest.raises(ValueError, match="1-D"):
        scoring.coerce_probabilities(np.asarray([[0.9, 0.1], [0.2, 0.8]]), 2)


def test_wrong_row_count_nan_and_out_of_range_are_rejected():
    with pytest.raises(ValueError, match="scores for"):
        scoring.coerce_probabilities(np.asarray([0.5]), 2)
    with pytest.raises(ValueError, match="outside"):
        scoring.coerce_probabilities(np.asarray([0.5, np.nan]), 2)
    with pytest.raises(ValueError, match="outside"):
        scoring.coerce_probabilities(np.asarray([0.5, 1.5]), 2)
