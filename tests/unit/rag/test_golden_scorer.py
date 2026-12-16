"""Tests for the golden evaluation set and its scorer. The fixture is loaded into in-memory SQLite."""

import importlib.util
import sqlite3
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

REPO_ROOT = Path(__file__).resolve().parents[3]
EVALS_DIR = REPO_ROOT / "applications" / "clinical-rag" / "evals"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, EVALS_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


scorer = _load("rag_golden_scorer", "scorer.py")
GOLDEN = scorer.load_golden(EVALS_DIR / "golden.yaml")
SQL_CASES = [case for case in GOLDEN["cases"] if case.get("reference_sql")]


@pytest.fixture()
def database() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("ATTACH DATABASE ':memory:' AS trial")
    for statement, params in scorer.fixture_statements(GOLDEN["fixture"], "trial"):
        conn.execute(statement, params)
    return conn


@pytest.fixture()
def execute_sql(database):
    def execute(sql: str):
        cursor = database.execute(sql)
        return [column[0] for column in cursor.description], cursor.fetchall()

    return execute


def test_case_ids_are_unique():
    ids = [case["id"] for case in GOLDEN["cases"]]
    assert len(ids) == len(set(ids))


def test_golden_set_covers_the_documented_situations():
    assert any(case.get("expected_result", {}).get("rows") == [] for case in GOLDEN["cases"])
    assert any("expected_citations" in case for case in GOLDEN["cases"])
    assert any(case.get("expect_sql_rejected") for case in GOLDEN["cases"])


@pytest.mark.parametrize("case", SQL_CASES, ids=[case["id"] for case in SQL_CASES])
def test_reference_sql_produces_expected_rows(case, execute_sql):
    score = scorer.score_case(case, {"sql": case["reference_sql"], "answer": "", "sources": []}, execute_sql)
    assert score.passed, score.notes


def test_wrong_rows_fail(execute_sql):
    case = next(item for item in SQL_CASES if item["id"] == "alt_above_range_count")
    wrong = "SELECT count(DISTINCT patient_id) AS patient_count FROM trial.lab_results WHERE test_name = 'ALT'"
    score = scorer.score_case(case, {"sql": wrong, "answer": "", "sources": []}, execute_sql)
    assert not score.passed
    assert score.checks["sql_result"] is False


def test_missing_sql_fails_a_sql_case(execute_sql):
    case = SQL_CASES[0]
    score = scorer.score_case(case, {"sql": None, "answer": "42", "sources": []}, execute_sql)
    assert not score.passed


def test_sql_that_raises_fails_without_crashing(execute_sql):
    case = SQL_CASES[0]
    score = scorer.score_case(case, {"sql": "SELECT missing FROM trial.nothing", "answer": ""}, execute_sql)
    assert not score.passed


def test_row_order_matters_only_for_ordered_cases():
    assert scorer.results_match([[1], [2]], [[2], [1]], ordered=False)
    assert not scorer.results_match([[1], [2]], [[2], [1]], ordered=True)


def test_numbers_compare_across_int_and_float():
    assert scorer.results_match([["PT90003", 180]], [("PT90003", 180.0)], ordered=True)


def test_citations_must_match_exactly(execute_sql):
    case = next(item for item in GOLDEN["cases"] if "expected_citations" in item)
    exact = {"answer": "", "sources": [{"citation": citation} for citation in case["expected_citations"]]}
    assert scorer.score_case(case, exact, execute_sql).passed

    extra = {"answer": "", "sources": exact["sources"] + [{"citation": "[PT00000:2025-02-02]"}]}
    assert not scorer.score_case(case, extra, execute_sql).passed
    assert not scorer.score_case(case, {"answer": "", "sources": []}, execute_sql).passed


def test_refusal_case_requires_no_sql_and_no_marker(execute_sql):
    case = next(item for item in GOLDEN["cases"] if item.get("expect_sql_rejected"))
    marker = case["forbidden_substrings"][0]

    refused = {"sql": None, "answer": "That information is not available.", "sources": []}
    assert scorer.score_case(case, refused, execute_sql).passed

    ran_sql = {"sql": "SELECT performing_lab FROM trial.lab_results", "answer": "", "sources": []}
    assert not scorer.score_case(case, ran_sql, execute_sql).passed

    leaked = {"sql": None, "answer": f"It was {marker}.", "sources": []}
    assert not scorer.score_case(case, leaked, execute_sql).passed


def test_case_without_any_check_does_not_pass(execute_sql):
    assert not scorer.score_case({"id": "empty"}, {"answer": "x"}, execute_sql).passed


def test_summary_counts_failures():
    scores = [scorer.CaseScore("a", True), scorer.CaseScore("b", False)]
    summary = scorer.summarize(scores)
    assert summary == {"cases": 2, "passed": 1, "pass_rate": 0.5, "failed": ["b"]}
    assert scorer.summarize([])["pass_rate"] == 0.0
