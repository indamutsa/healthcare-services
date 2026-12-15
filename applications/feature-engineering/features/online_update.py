"""
Latest-per-patient selection and stale-write rejection for the online store.

Pure helpers shared by feature_store.py. The Spark code selects the same row
per patient (greatest timestamp, then a content hash as a deterministic
tie-break); latest_per_patient states that rule in pandas.
"""

from datetime import datetime, timezone

import pandas as pd

UPDATED_AT_MS_FIELD = "updated_at_ms"

# KEYS[1] = patient hash; ARGV[1] = feature timestamp in epoch milliseconds,
# ARGV[2] = TTL in seconds, ARGV[3..] = field/value pairs.
# An older feature set never replaces a newer one. An equal timestamp replaces,
# so rerunning the same date is idempotent. The hash is replaced as a whole.
UPDATE_IF_NEWER_LUA = """
local current = redis.call('HGET', KEYS[1], '%s')
if current and tonumber(current) > tonumber(ARGV[1]) then
    return 0
end
redis.call('DEL', KEYS[1])
redis.call('HSET', KEYS[1], unpack(ARGV, 3))
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[2]))
return 1
""" % UPDATED_AT_MS_FIELD


def to_epoch_ms(value: datetime) -> int:
    """Convert a datetime to epoch milliseconds; naive values are read as UTC."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return int(value.timestamp() * 1000)


def is_stale(stored_ms, incoming_ms: int) -> bool:
    """True when the stored feature set is strictly newer than the incoming one."""
    return stored_ms is not None and int(stored_ms) > int(incoming_ms)


def latest_per_patient(
    df: pd.DataFrame,
    patient_col: str = "patient_id",
    ts_col: str = "timestamp",
    tie_break_cols=None,
) -> pd.DataFrame:
    """Keep one row per patient: greatest timestamp, ties resolved deterministically."""
    ordered = df.dropna(subset=[ts_col])
    sort_cols = [patient_col, ts_col] + list(tie_break_cols or [])
    ordered = ordered.sort_values(sort_cols, kind="stable")
    return ordered.groupby(patient_col, sort=True).tail(1).reset_index(drop=True)
