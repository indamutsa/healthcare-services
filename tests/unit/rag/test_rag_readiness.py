"""Tests for the /ready evaluation logic."""

import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
READINESS_PATH = REPO_ROOT / "applications" / "clinical-rag" / "app" / "readiness.py"


def _load():
    spec = importlib.util.spec_from_file_location("rag_readiness", READINESS_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


readiness = _load()
NOW = datetime(2025, 1, 10, 12, 0, tzinfo=timezone.utc)
MAX_AGE = timedelta(hours=24)
COUNTS = {"trial.lab_results": 6, "rag.data_clinical_chunks": 12}


def revision(age_hours: float = 1, counts=None):
    return readiness.Revision(NOW - timedelta(hours=age_hours), COUNTS if counts is None else counts)


def problems(rev, live, age=MAX_AGE):
    return readiness.evaluate_readiness(rev, live, age, now=NOW)


def test_ready_when_fresh_and_counts_match():
    assert problems(revision(), dict(COUNTS)) == []


def test_not_ready_without_a_recorded_revision():
    assert problems(None, {}) == ["No completed ingest revision is recorded."]


def test_not_ready_when_the_revision_is_stale():
    result = problems(revision(age_hours=48), dict(COUNTS))
    assert any("older than the allowed age" in item for item in result)


def test_not_ready_when_a_table_is_missing_or_empty():
    live = {"trial.lab_results": 6}
    assert any("rag.data_clinical_chunks is missing" in item for item in problems(revision(), live))
    live = {"trial.lab_results": 6, "rag.data_clinical_chunks": 0}
    assert any("has no rows" in item for item in problems(revision(), live))


def test_not_ready_when_live_counts_differ_from_the_published_revision():
    live = {"trial.lab_results": 6, "rag.data_clinical_chunks": 3}
    result = problems(revision(), live)
    assert any("has 3 rows but the revision published 12" in item for item in result)


def test_not_ready_when_the_revision_lists_no_tables():
    assert any("no tables" in item for item in problems(revision(counts={}), {}))


def test_naive_timestamps_are_treated_as_utc():
    naive = readiness.Revision((NOW - timedelta(hours=1)).replace(tzinfo=None), COUNTS)
    assert problems(naive, dict(COUNTS)) == []
