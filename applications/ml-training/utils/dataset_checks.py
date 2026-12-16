"""
Dataset checks that fail early with row and class counts.

Pure pandas and numpy; no Spark or MLflow, so the checks run in unit tests.
"""

from datetime import date, datetime
from typing import Dict, Tuple

import numpy as np
import pandas as pd


def parse_date_range(start, end) -> Tuple[date, date]:
    """Parse an explicit YYYY-MM-DD range. Empty, malformed or reversed ranges fail."""
    if not start or not end:
        raise ValueError(
            "An explicit training date range is required: set data.start_date and "
            "data.end_date (TRAIN_START_DATE and TRAIN_END_DATE in the default config)."
        )
    try:
        first = datetime.strptime(str(start), "%Y-%m-%d").date()
        last = datetime.strptime(str(end), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"Training dates must be YYYY-MM-DD, got {start!r} and {end!r}") from None
    if first > last:
        raise ValueError(f"Training start date {first} is after end date {last}")
    return first, last


def class_counts(y: pd.Series) -> Dict[int, int]:
    """Return {class: count} for a label series."""
    return {int(k): int(v) for k, v in y.value_counts().sort_index().items()}


def drop_open_follow_up(df: pd.DataFrame, target_col: str) -> pd.DataFrame:
    """
    Drop rows whose label is missing (follow-up not complete) and report the count.

    The feature pipeline writes a null label, never 0, while the 24-hour follow-up
    is still open; training on those rows would learn from unknown outcomes.
    """
    labelled = df[df[target_col].notna()]
    dropped = len(df) - len(labelled)
    if dropped:
        print(f"[INFO] Excluded {dropped:,} rows with incomplete label follow-up")
    return labelled


def validate_target(y: pd.Series, name: str) -> None:
    """Require a non-empty, binary, two-class label series."""
    if len(y) == 0:
        raise ValueError(f"{name} has 0 rows")
    values = set(y.unique().tolist())
    if not values <= {0, 1}:
        raise ValueError(f"{name} labels must be 0 or 1, found {sorted(values)}")
    if len(values) < 2:
        raise ValueError(f"{name} has a single class: {class_counts(y)} ({len(y)} rows)")


def temporal_split_positions(
    timestamps: pd.Series,
    train_ratio: float,
    val_ratio: float,
    embargo_hours: float = 0.0,
):
    """
    Split row labels into train, validation and test by time.

    Rows are ordered by timestamp and cut by ratio. Labels look forward, so a row
    close to a cut would otherwise be scored on events that fall inside the next
    split. Rows within embargo_hours before the next split's first timestamp are
    dropped from the earlier split.

    Returns (train_index, val_index, test_index) of index labels.
    """
    if not 0 < train_ratio < 1 or not 0 <= val_ratio < 1 or train_ratio + val_ratio >= 1:
        raise ValueError("Split ratios must leave a non-empty test share")
    ordered = pd.to_datetime(timestamps).sort_values(kind="stable")
    n = len(ordered)
    train_end = int(train_ratio * n)
    val_end = int((train_ratio + val_ratio) * n)

    train, val, test = ordered.iloc[:train_end], ordered.iloc[train_end:val_end], ordered.iloc[val_end:]
    embargo = pd.Timedelta(hours=embargo_hours)
    if embargo > pd.Timedelta(0):
        if len(val):
            train = train[train <= val.iloc[0] - embargo]
        if len(test):
            val = val[val <= test.iloc[0] - embargo]
    return train.index, val.index, test.index


def validate_splits(y_train: pd.Series, y_val: pd.Series, y_test: pd.Series) -> None:
    """Require every split to be non-empty and contain both classes."""
    for name, y in (("train", y_train), ("validation", y_val), ("test", y_test)):
        validate_target(y, f"{name} split")
