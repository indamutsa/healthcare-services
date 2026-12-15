"""Tests for the clinical RAG SQL guard. Imports the real module; requires sqlglot."""

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
GUARD_PATH = REPO_ROOT / "applications" / "clinical-rag" / "app" / "sql_guard.py"


def _load_guard():
    spec = importlib.util.spec_from_file_location("rag_sql_guard", GUARD_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


guard = _load_guard()
SCHEMA = "trial"
TABLES = {"lab_results", "medications"}


def check(sql: str, **kwargs) -> str:
    return guard.validate(sql, SCHEMA, 200, allowed_tables=TABLES, **kwargs)


def test_accepts_qualified_select_and_adds_limit():
    result = check("SELECT patient_id, value FROM trial.lab_results WHERE test_name = 'ALT'")
    assert "LIMIT 200" in result
    assert "trial.lab_results" in result


def test_accepts_aggregate_functions_on_the_allowlist():
    result = check("SELECT test_name, count(*), avg(value) FROM trial.lab_results GROUP BY test_name")
    assert "LIMIT 200" in result


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO trial.lab_results (patient_id) VALUES ('PT1')",
        "UPDATE trial.lab_results SET value = 0",
        "DELETE FROM trial.lab_results",
        "DROP TABLE trial.lab_results",
        "CREATE TABLE trial.copy_of_labs AS SELECT * FROM trial.lab_results",
        "TRUNCATE TABLE trial.lab_results",
        "ALTER TABLE trial.lab_results ADD COLUMN x int",
    ],
)
def test_rejects_writes_and_ddl(sql):
    with pytest.raises(guard.UnsafeSQLError):
        check(sql)


def test_rejects_data_modifying_cte():
    sql = "WITH gone AS (DELETE FROM trial.lab_results RETURNING *) SELECT * FROM gone"
    with pytest.raises(guard.UnsafeSQLError):
        check(sql)


def test_rejects_select_into():
    with pytest.raises(guard.UnsafeSQLError):
        check("SELECT patient_id INTO trial.stolen FROM trial.lab_results")


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1; DROP TABLE trial.lab_results",
        "SELECT patient_id FROM trial.lab_results; SELECT patient_id FROM trial.medications",
    ],
)
def test_rejects_multiple_statements(sql):
    with pytest.raises(guard.UnsafeSQLError):
        check(sql)


def test_rejects_unparseable_input():
    with pytest.raises(guard.UnsafeSQLError):
        check("SELECT patient_id FROM trial.lab_results WHERE (")


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT pg_sleep(10)",
        "SELECT pg_read_file('/etc/hostname')",
        "SELECT lo_import('/etc/hostname')",
        "SELECT dblink('host=elsewhere', 'SELECT 1')",
        "SELECT version()",
        "SELECT current_setting('server_version')",
    ],
)
def test_rejects_functions_outside_the_allowlist(sql):
    with pytest.raises(guard.UnsafeSQLError):
        check(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM pg_catalog.pg_user",
        "SELECT patient_id FROM lab_results",
        "SELECT * FROM trial.not_a_trial_table",
        "SELECT * FROM otherdb.trial.lab_results",
    ],
)
def test_rejects_tables_outside_the_trial_schema_or_allowlist(sql):
    with pytest.raises(guard.UnsafeSQLError):
        check(sql)


def test_clamps_a_larger_limit_and_keeps_a_smaller_one():
    assert "LIMIT 200" in check("SELECT patient_id FROM trial.lab_results LIMIT 5000")
    assert "LIMIT 5" in check("SELECT patient_id FROM trial.lab_results LIMIT 5")


def test_rejects_a_negative_limit():
    with pytest.raises(guard.UnsafeSQLError):
        check("SELECT patient_id FROM trial.lab_results LIMIT -1")


def test_row_limit_must_be_positive():
    with pytest.raises(ValueError):
        guard.validate("SELECT 1", SCHEMA, 0)


RESTRICTED = {"performing_lab", "administered_by"}


def test_rejects_a_restricted_column():
    with pytest.raises(guard.UnsafeSQLError):
        check("SELECT performing_lab FROM trial.lab_results", restricted_columns=RESTRICTED)


def test_rejects_a_restricted_column_hidden_behind_an_alias_or_aggregate():
    for sql in (
        "SELECT performing_lab AS patient_id FROM trial.lab_results",
        "SELECT count(performing_lab) FROM trial.lab_results",
        "SELECT patient_id FROM trial.lab_results WHERE performing_lab = 'x'",
        "SELECT patient_id FROM trial.lab_results ORDER BY performing_lab",
    ):
        with pytest.raises(guard.UnsafeSQLError):
            check(sql, restricted_columns=RESTRICTED)


def test_rejects_wildcard_projection_when_columns_are_restricted():
    with pytest.raises(guard.UnsafeSQLError):
        check("SELECT * FROM trial.lab_results", restricted_columns=RESTRICTED)


def test_allows_count_star_and_approved_columns_when_columns_are_restricted():
    result = check(
        "SELECT test_name, count(*) FROM trial.lab_results GROUP BY test_name",
        restricted_columns=RESTRICTED,
    )
    assert "LIMIT 200" in result
