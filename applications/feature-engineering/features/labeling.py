"""
Reference semantics for the forward-looking adverse-event label.

The Spark implementation in pipeline.py (FeatureEngineeringPipeline.create_labels)
follows the same rules; this module states them in plain pandas so they can be
checked without Spark.

Rules, for a prediction timestamp t and a window of W hours:
  * label = 1 when the patient has an event with t < event_time <= t + W.
    Events at or before t never count; an event exactly at t + W does.
  * the follow-up is complete only when t + W <= as_of. Rows whose follow-up
    is still open get a missing label (not 0) and must be excluded from training.
  * the window is anchored to each row's timestamp, so it crosses day and
    partition boundaries; callers must load events up to t + W.
"""

import numpy as np
import pandas as pd


def _utc_ns(values) -> np.ndarray:
    """Return datetimes as UTC-naive datetime64[ns]; naive input is read as UTC."""
    index = pd.DatetimeIndex(pd.to_datetime(values, utc=True))
    return index.tz_localize(None).to_numpy(dtype="datetime64[ns]")


def forward_labels(
    rows: pd.DataFrame,
    events: pd.DataFrame,
    window_hours: int,
    as_of,
    patient_col: str = "patient_id",
    ts_col: str = "timestamp",
    event_ts_col: str = "event_timestamp",
) -> pd.Series:
    """
    Label each row against events in the following window_hours.

    Returns an Int64 Series aligned to rows.index: 1 or 0 when the follow-up is
    complete, <NA> when it is not.
    """
    if window_hours <= 0:
        raise ValueError("window_hours must be positive")
    if not rows.index.is_unique:
        raise ValueError("rows must have a unique index")

    window = np.timedelta64(int(window_hours), "h")
    as_of_ns = _utc_ns(pd.DatetimeIndex([as_of]))[0]

    labels = pd.Series(pd.array([pd.NA] * len(rows), dtype="Int64"), index=rows.index)
    if rows.empty:
        return labels

    event_times = {
        patient: np.sort(_utc_ns(group))
        for patient, group in events.groupby(patient_col)[event_ts_col]
    }
    no_events = np.array([], dtype="datetime64[ns]")

    for patient, group in rows.groupby(patient_col):
        starts = _utc_ns(group[ts_col])
        ends = starts + window
        patient_events = event_times.get(patient, no_events)
        # First event strictly after the start, last event at or before the end.
        first = np.searchsorted(patient_events, starts, side="right")
        last = np.searchsorted(patient_events, ends, side="right")
        positive = (last > first).astype(int)
        complete = ends <= as_of_ns
        values = pd.array(np.where(complete, positive, -1), dtype="Int64")
        values[~complete] = pd.NA
        labels.loc[group.index] = values

    return labels
