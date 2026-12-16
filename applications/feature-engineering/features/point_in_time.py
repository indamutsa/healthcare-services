"""
Reference semantics for point-in-time lab and medication features.

The Spark generators (lab_features.py, medication_features.py) follow the same
rules; this module states them in plain pandas so they can be checked without
Spark.

Rules, for a prediction timestamp t:
  * an observation is visible only when observation_time <= t;
  * "latest" is the visible observation with the greatest time;
  * recency is t minus that observation time, never the wall-clock date of the run;
  * a windowed count covers visible observations with t - window < time <= t.
Appending an observation later than t therefore never changes the features of t.
"""

import numpy as np
import pandas as pd

SECONDS_PER_DAY = 86400.0


def _utc(series: pd.Series) -> pd.Series:
    """Return datetimes as UTC-naive; naive input is read as UTC."""
    return pd.to_datetime(series, utc=True).dt.tz_localize(None)


def point_in_time_latest(
    rows: pd.DataFrame,
    observations: pd.DataFrame,
    value_col: str,
    by: str = "patient_id",
    ts_col: str = "timestamp",
    obs_ts_col: str = "timestamp",
) -> pd.DataFrame:
    """
    Attach the latest visible observation to each row.

    Returns a frame aligned to rows.index with two columns:
      <value_col>            latest visible value, NaN when none is visible
      <value_col>_days_since days between the row timestamp and that observation
    """
    if not rows.index.is_unique:
        raise ValueError("rows must have a unique index")

    left = pd.DataFrame({
        "_row": rows.index,
        by: rows[by].to_numpy(),
        "_ts": _utc(rows[ts_col]).to_numpy(),
    }).sort_values("_ts", kind="stable")
    right = pd.DataFrame({
        by: observations[by].to_numpy(),
        "_obs_ts": _utc(observations[obs_ts_col]).to_numpy(),
        value_col: observations[value_col].to_numpy(),
    }).sort_values("_obs_ts", kind="stable")

    merged = pd.merge_asof(
        left, right, left_on="_ts", right_on="_obs_ts", by=by,
        direction="backward", allow_exact_matches=True,
    )
    days = (merged["_ts"] - merged["_obs_ts"]).dt.total_seconds() / SECONDS_PER_DAY
    result = pd.DataFrame({
        "_row": merged["_row"],
        value_col: merged[value_col],
        f"{value_col}_days_since": days,
    }).set_index("_row")
    return result.reindex(rows.index)


def windowed_count(
    rows: pd.DataFrame,
    observations: pd.DataFrame,
    window_hours: float,
    by: str = "patient_id",
    ts_col: str = "timestamp",
    obs_ts_col: str = "timestamp",
) -> pd.Series:
    """Count visible observations with t - window < time <= t for each row."""
    window = np.timedelta64(int(window_hours * 3600), "s")
    obs_by_patient = {
        patient: np.sort(_utc(group).to_numpy())
        for patient, group in observations.groupby(by)[obs_ts_col]
    }
    empty = np.array([], dtype="datetime64[ns]")

    counts = pd.Series(0, index=rows.index, dtype="int64")
    for patient, group in rows.groupby(by):
        times = obs_by_patient.get(patient, empty)
        ends = _utc(group[ts_col]).to_numpy()
        upper = np.searchsorted(times, ends, side="right")            # time <= t
        lower = np.searchsorted(times, ends - window, side="right")   # time > t - window
        counts.loc[group.index] = upper - lower
    return counts
