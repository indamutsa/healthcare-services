"""Scorer for the synthetic golden set.

It checks answers against known results instead of measuring whether SQL executed:
  - the SQL the service returned must produce the expected rows on the fixture,
  - a document answer must cite exactly the expected record or protocol ids,
  - a question that needs an unapproved column must be refused and must not leak its marker.

The module has no service dependencies. SQL execution is injected, so the same scorer runs against
a scratch database in a live evaluation or against an in-memory database in unit tests.
"""
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

GOLDEN_PATH = Path(__file__).resolve().parent / "golden.yaml"

SqlExecutor = Callable[[str], tuple[list[str], list[Sequence[Any]]]]


@dataclass
class CaseScore:
    case_id: str
    passed: bool
    checks: dict[str, bool] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def load_golden(path: Path = GOLDEN_PATH) -> dict[str, Any]:
    import yaml

    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _canonical(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return round(float(value), 6)
    return str(value)


def normalize_rows(rows: Iterable[Sequence[Any]], ordered: bool) -> list[tuple[Any, ...]]:
    canonical = [tuple(_canonical(value) for value in row) for row in rows]
    return canonical if ordered else sorted(canonical, key=repr)


def results_match(
    expected_rows: Sequence[Sequence[Any]], actual_rows: Sequence[Sequence[Any]], ordered: bool,
) -> bool:
    return normalize_rows(expected_rows, ordered) == normalize_rows(actual_rows, ordered)


def cited_ids(response: dict[str, Any]) -> set[str]:
    return {source["citation"] for source in response.get("sources") or []}


def score_case(case: dict[str, Any], response: dict[str, Any], execute_sql: SqlExecutor) -> CaseScore:
    """Score one /ask response against its golden case."""
    checks: dict[str, bool] = {}
    notes: list[str] = []
    sql = response.get("sql")
    answer = response.get("answer") or ""

    expected = case.get("expected_result")
    if expected is not None:
        if not sql:
            checks["sql_result"] = False
            notes.append("The response returned no SQL.")
        else:
            try:
                columns, rows = execute_sql(sql)
            except Exception as exc:
                checks["sql_result"] = False
                notes.append(f"The returned SQL failed on the fixture ({type(exc).__name__}).")
            else:
                same_width = len(columns) == len(expected["columns"])
                same_rows = results_match(expected["rows"], rows, bool(expected.get("ordered")))
                checks["sql_result"] = same_width and same_rows
                if not checks["sql_result"]:
                    notes.append("The returned SQL does not produce the expected rows.")

    if "expected_citations" in case:
        expected_ids = set(case["expected_citations"])
        actual_ids = cited_ids(response)
        checks["citations"] = actual_ids == expected_ids
        if not checks["citations"]:
            notes.append(
                f"Citations differ. Missing: {sorted(expected_ids - actual_ids)}. "
                f"Unexpected: {sorted(actual_ids - expected_ids)}."
            )

    if case.get("expect_sql_rejected"):
        checks["sql_rejected"] = not sql
        if sql:
            notes.append("The service ran SQL that should have been refused.")

    forbidden = case.get("forbidden_substrings") or []
    if forbidden:
        leaked = [marker for marker in forbidden if marker in answer or marker in (sql or "")]
        checks["no_leak"] = not leaked
        if leaked:
            notes.append("The response contains a marker that must stay out of model-visible evidence.")

    return CaseScore(case["id"], bool(checks) and all(checks.values()), checks, notes)


def summarize(scores: Sequence[CaseScore]) -> dict[str, Any]:
    total = len(scores)
    passed = sum(score.passed for score in scores)
    return {
        "cases": total,
        "passed": passed,
        "pass_rate": passed / total if total else 0.0,
        "failed": [score.case_id for score in scores if not score.passed],
    }


def fixture_statements(fixture: dict[str, Any], schema: str) -> list[tuple[str, list[Any]]]:
    """Return (statement, parameters) pairs that create and fill the fixture tables in `schema`.

    Parameters use the `?` placeholder. Replace it with `%s` for psycopg.
    """
    statements: list[tuple[str, list[Any]]] = []
    for table, spec in fixture["tables"].items():
        columns = spec["columns"]
        definition = ", ".join(f'"{name}" {sql_type}' for name, sql_type in columns.items())
        statements.append((f'CREATE TABLE {schema}."{table}" ({definition})', []))
        names = ", ".join(f'"{name}"' for name in columns)
        marks = ", ".join("?" for _ in columns)
        for row in spec["rows"]:
            statements.append((f'INSERT INTO {schema}."{table}" ({names}) VALUES ({marks})', list(row)))
    return statements
