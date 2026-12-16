"""
Pure scoring helpers: cache keys, score encoding and probability checks.

Only numpy, pandas and the standard library are used so the rules can be unit
tested without Redis, MLflow or FastAPI. The cache holds one number per key
(the model score); everything that identifies a person comes from the current
request and is attached by build_result_fields on every call, hit or miss.
"""

import hashlib
import json
import math
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np

CACHE_KEY_PREFIX = "prediction-score:v1"


def missing_features(required: Optional[Sequence[str]], provided: Mapping[str, Any]) -> List[str]:
    """Return required feature names absent from the request, in training order."""
    if not required:
        return []
    return [name for name in required if name not in provided]


def cache_key(
    model_name: str,
    model_version: str,
    features: Mapping[str, float],
    feature_names: Optional[Sequence[str]] = None,
) -> str:
    """
    Build the cache key for one feature vector scored by one model version.

    The key holds the model name and version plus a digest of the feature values,
    so a new model version never reads an older model's score. When the model's
    feature names are known only those features are hashed, so unrelated extra
    request fields do not split the cache. Patient fields are never part of it.
    """
    selected = {name: features[name] for name in feature_names} if feature_names else dict(features)
    serialized = json.dumps(selected, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    return f"{CACHE_KEY_PREFIX}:{model_name}:{model_version}:{digest}"


def encode_score(probability: float) -> str:
    """Serialize one probability for the cache."""
    return repr(float(probability))


def decode_score(raw: Any) -> Optional[float]:
    """Read a cached score; anything that is not a probability in [0, 1] is a miss."""
    if raw is None:
        return None
    try:
        text = raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else str(raw)
        value = float(text)
    except (UnicodeDecodeError, ValueError):
        return None
    if not math.isfinite(value) or value < 0.0 or value > 1.0:
        return None
    return value


def plan_scoring(cached: Sequence[Optional[float]]):
    """Split request positions into cache hits {position: score} and positions to score."""
    hits = {position: score for position, score in enumerate(cached) if score is not None}
    misses = [position for position in range(len(cached)) if position not in hits]
    return hits, misses


def coerce_probabilities(raw_output: Any, expected_rows: int) -> np.ndarray:
    """
    Check model output and return one probability per row as a 1-D float array.

    The registered artifact returns P(positive class). Integer or boolean output
    is class labels, not probabilities, and is rejected, as are wrong lengths,
    two-dimensional output, NaN and values outside [0, 1].
    """
    if isinstance(raw_output, tuple):
        raw_output = raw_output[0]
    array = np.asarray(raw_output)
    if array.ndim == 2 and array.shape[1] == 1:
        array = array[:, 0]
    if array.ndim != 1:
        raise ValueError(f"Model output must be 1-D probabilities, got shape {array.shape}")
    if not np.issubdtype(array.dtype, np.floating):
        raise ValueError(f"Model output has dtype {array.dtype}; expected float probabilities")
    if array.shape[0] != expected_rows:
        raise ValueError(f"Model returned {array.shape[0]} scores for {expected_rows} rows")
    if not np.all(np.isfinite(array)) or array.min() < 0.0 or array.max() > 1.0:
        raise ValueError("Model output contains values outside [0, 1]")
    return array.astype("float64")


def build_result_fields(
    patient_id: Optional[str],
    metadata: Optional[Dict[str, Any]],
    probability: float,
    threshold: float,
) -> Dict[str, Any]:
    """Assemble one result from the current request's patient fields and a score."""
    return {
        "patient_id": patient_id,
        "probability": float(probability),
        "predicted_class": int(probability >= threshold),
        "threshold": threshold,
        "metadata": metadata,
    }
