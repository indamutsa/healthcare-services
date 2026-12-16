"""Schema validation and positive-class probability output.

Pure numpy and pandas so it can be tested without MLflow or scikit-learn.
"""

from typing import List, Sequence

import numpy as np
import pandas as pd


def validate_schema(frame: pd.DataFrame, feature_names: Sequence[str]) -> pd.DataFrame:
    """
    Return the frame restricted to feature_names, in training order, as float64.

    Missing columns raise ValueError (the whole request fails rather than being
    imputed silently). Extra columns are ignored. Values that cannot be read as
    numbers raise ValueError; empty cells become NaN and are left to the
    imputer fitted in training.
    """
    missing: List[str] = [name for name in feature_names if name not in frame.columns]
    if missing:
        raise ValueError(f"Missing required features: {', '.join(missing)}")
    ordered = frame.loc[:, list(feature_names)]
    try:
        return ordered.apply(pd.to_numeric, errors="raise").astype("float64")
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Non-numeric feature value: {exc}") from None


def positive_class_probability(estimator, features, positive_label=1) -> np.ndarray:
    """
    Return P(positive class) for each row as a 1-D float array in [0, 1].

    The column is chosen by the estimator's classes_, not by position, and the
    result is checked so a label array or a mis-shaped output can never be
    reported as a probability.
    """
    probabilities = np.asarray(estimator.predict_proba(features), dtype="float64")
    if probabilities.ndim != 2:
        raise ValueError("predict_proba must return a 2-D array")

    classes = list(getattr(estimator, "classes_", []))
    if positive_label not in classes:
        raise ValueError(f"Positive class {positive_label!r} not in estimator classes {classes}")
    column = probabilities[:, classes.index(positive_label)]

    if not np.all(np.isfinite(column)) or column.min() < 0.0 or column.max() > 1.0:
        raise ValueError("Positive-class probability outside [0, 1]")
    return column
