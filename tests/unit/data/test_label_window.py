"""Forward 24-hour label: window edges, cross-midnight events and open follow-up."""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
MODULE_PATH = REPO_ROOT / "applications" / "feature-engineering" / "features" / "labeling.py"


def _load():
    spec = importlib.util.spec_from_file_location("feature_labeling", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


labeling = _load()

AS_OF = "2025-02-01T00:00:00Z"


def rows(*stamps, patient="p1"):
    return pd.DataFrame({
        "patient_id": [patient] * len(stamps),
        "timestamp": pd.to_datetime(list(stamps)),
    })


def events(*stamps, patient="p1"):
    return pd.DataFrame({
        "patient_id": [patient] * len(stamps),
        "event_timestamp": pd.to_datetime(list(stamps)),
    })


def label(row_stamps, event_stamps, as_of=AS_OF, window=24, **kwargs):
    result = labeling.forward_labels(
        rows(*row_stamps, **kwargs), events(*event_stamps, **kwargs), window, as_of
    )
    return result.tolist()


def test_event_inside_the_next_24_hours_is_positive():
    assert label(["2025-01-10 08:00"], ["2025-01-10 20:00"]) == [1]


def test_event_exactly_at_window_end_counts_one_second_later_does_not():
    assert label(["2025-01-10 08:00"], ["2025-01-11 08:00:00"]) == [1]
    assert label(["2025-01-10 08:00"], ["2025-01-11 08:00:01"]) == [0]


def test_event_at_or_before_the_prediction_time_does_not_count():
    assert label(["2025-01-10 08:00"], ["2025-01-10 08:00"]) == [0]
    assert label(["2025-01-10 08:00"], ["2025-01-10 07:59", "2025-01-09 12:00"]) == [0]


def test_window_crosses_midnight_into_the_next_partition():
    # Row on 2025-01-10 23:00, event on 2025-01-11 10:00: a different date partition.
    assert label(["2025-01-10 23:00"], ["2025-01-11 10:00"]) == [1]


def test_each_row_gets_its_own_window_not_the_partition_day():
    result = label(
        ["2025-01-10 01:00", "2025-01-10 23:00"],
        ["2025-01-10 12:00"],
    )
    # The 01:00 row sees the 12:00 event ahead of it; the 23:00 row sees it only in the past.
    assert result == [1, 0]


def test_events_of_other_patients_do_not_count():
    result = labeling.forward_labels(
        rows("2025-01-10 08:00", patient="p1"),
        events("2025-01-10 09:00", patient="p2"),
        24,
        AS_OF,
    )
    assert result.tolist() == [0]


def test_patient_without_any_event_is_negative_not_missing():
    no_events = pd.DataFrame({"patient_id": [], "event_timestamp": pd.to_datetime([])})
    result = labeling.forward_labels(rows("2025-01-10 08:00"), no_events, 24, AS_OF)
    assert result.tolist() == [0]


def test_open_follow_up_is_missing_not_negative():
    # as_of is 6 hours after the row: the 24-hour window is not complete yet.
    result = label(["2025-01-10 08:00"], [], as_of="2025-01-10T14:00:00Z")
    assert result == [pd.NA]


def test_follow_up_is_complete_exactly_at_window_end():
    assert label(["2025-01-10 08:00"], [], as_of="2025-01-11T08:00:00Z") == [0]


def test_naive_timestamps_are_read_as_utc():
    result = labeling.forward_labels(
        rows("2025-01-10 08:00"), events("2025-01-10 09:00"), 24, pd.Timestamp("2025-02-01")
    )
    assert result.tolist() == [1]


def test_labels_align_with_the_row_index():
    frame = rows("2025-01-10 08:00", "2025-01-10 09:00")
    frame.index = [7, 3]
    result = labeling.forward_labels(frame, events("2025-01-10 08:30"), 24, AS_OF)
    assert list(result.index) == [7, 3]
    assert result.tolist() == [1, 0]


def test_rejects_duplicate_index_and_bad_window():
    frame = rows("2025-01-10 08:00", "2025-01-10 09:00")
    frame.index = [0, 0]
    with pytest.raises(ValueError):
        labeling.forward_labels(frame, events(), 24, AS_OF)
    with pytest.raises(ValueError):
        labeling.forward_labels(rows("2025-01-10 08:00"), events(), 0, AS_OF)
