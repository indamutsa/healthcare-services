"""Tests for the staged publish logic, using a fake database connection."""

import importlib.util
import json
from contextlib import contextmanager
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
STAGING_PATH = REPO_ROOT / "applications" / "clinical-rag" / "ingest" / "staging.py"


def _load():
    spec = importlib.util.spec_from_file_location("rag_staging", STAGING_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


staging = _load()


def q(schema: str, table: str) -> str:
    return f'"{schema}"."{table}"'


class FakeDB:
    """Minimal in-memory model of the statements the staging module issues.

    Changes made inside a transaction are applied on commit and discarded on error,
    which is the behaviour the publish step relies on.
    """

    def __init__(self, tables: dict[str, int], fail_on: str | None = None):
        self.tables = dict(tables)
        self.revisions: list[dict] = []
        self.log: list[str] = []
        self.fail_on = fail_on
        self.columns = ["node_id", "text", "embedding"]
        self._pending: tuple[dict, list] | None = None

    # connection interface
    @contextmanager
    def transaction(self):
        self.log.append("BEGIN")
        snapshot = (dict(self.tables), list(self.revisions))
        try:
            yield
        except Exception:
            self.tables, self.revisions = snapshot
            self.log.append("ROLLBACK")
            raise
        self.log.append("COMMIT")

    @contextmanager
    def cursor(self):
        yield FakeCursor(self)


class FakeCursor:
    def __init__(self, db: FakeDB):
        self.db = db
        self._row = None
        self._rows: list[tuple] = []

    def execute(self, statement: str, params=None):
        db = self.db
        db.log.append(statement)
        if db.fail_on and db.fail_on in statement:
            raise RuntimeError("simulated database failure")
        if statement.startswith("SELECT to_regclass"):
            name = params[0]
            self._row = (name,) if name in db.tables else (None,)
        elif statement.startswith("SELECT count(*) FROM"):
            self._row = (db.tables[statement.split("FROM ", 1)[1]],)
        elif "FROM information_schema.columns" in statement:
            self._rows = [(column,) for column in db.columns]
        elif "FROM pg_indexes" in statement:
            self._rows = []
        elif statement.startswith("DELETE FROM"):
            db.tables[statement.split("FROM ", 1)[1]] = 0
        elif statement.startswith("INSERT INTO") and "SELECT" in statement:
            target = statement.split("INSERT INTO ", 1)[1].split(" (", 1)[0]
            source = statement.rsplit("FROM ", 1)[1]
            db.tables[target] += db.tables[source]
        elif statement.startswith("INSERT INTO") and "ingest_revision" in statement:
            db.revisions.append(json.loads(params[0]))
        elif statement.startswith("DROP TABLE IF EXISTS"):
            db.tables.pop(statement.split("EXISTS ", 1)[1], None)
        elif statement.startswith("DROP TABLE"):
            db.tables.pop(statement.split("TABLE ", 1)[1])
        elif statement.startswith("ALTER TABLE") and "RENAME TO" in statement:
            old, new = statement.split("ALTER TABLE ", 1)[1].split(" RENAME TO ")
            schema = old.split(".")[0]
            db.tables[f"{schema}.{new}"] = db.tables.pop(old)

    def fetchone(self):
        return self._row

    def fetchall(self):
        return self._rows


LABS = staging.StagedTable("trial", "lab_results")
CHUNKS = staging.StagedTable("rag", "data_clinical_chunks")


def build_db(**overrides) -> FakeDB:
    tables = {
        q("trial", "lab_results"): 10,
        q("trial", "lab_results__staging"): 3,
        q("rag", "data_clinical_chunks"): 20,
        q("rag", "data_clinical_chunks__staging"): 8,
    }
    tables.update(overrides.pop("tables", {}))
    return FakeDB(tables, **overrides)


def test_staging_names_and_quoting():
    assert LABS.staging == "lab_results__staging"
    assert LABS.key == "trial.lab_results"
    assert staging.quote_ident('we"ird') == '"we""ird"'


def test_verify_staged_returns_counts_keyed_by_table():
    db = build_db()
    counts = staging.verify_staged(db, [LABS, CHUNKS], required={LABS.key, CHUNKS.key})
    assert counts == {"trial.lab_results": 3, "rag.data_clinical_chunks": 8}


def test_verify_staged_rejects_an_empty_required_table():
    db = build_db(tables={q("trial", "lab_results__staging"): 0})
    with pytest.raises(staging.StagingError, match="no rows"):
        staging.verify_staged(db, [LABS, CHUNKS], required={LABS.key})


def test_verify_staged_rejects_a_missing_staging_table():
    db = build_db()
    del db.tables[q("rag", "data_clinical_chunks__staging")]
    with pytest.raises(staging.StagingError, match="was not built"):
        staging.verify_staged(db, [LABS, CHUNKS], required=set())


def test_publish_replaces_live_contents_and_removes_staging():
    db = build_db()
    counts = {"trial.lab_results": 3, "rag.data_clinical_chunks": 8}
    staging.publish(db, [LABS, CHUNKS], counts, "rag")

    assert db.tables[q("trial", "lab_results")] == 3
    assert db.tables[q("rag", "data_clinical_chunks")] == 8
    assert q("trial", "lab_results__staging") not in db.tables
    assert q("rag", "data_clinical_chunks__staging") not in db.tables
    assert db.revisions == [counts]
    assert db.log[0] == "BEGIN" and db.log[-1] == "COMMIT"


def test_publish_clears_each_live_table_before_copying_from_staging():
    db = build_db()
    staging.publish(db, [LABS], {"trial.lab_results": 3}, "rag")
    statements = [item for item in db.log if item.startswith(("DELETE", "INSERT INTO", "DROP"))]
    assert statements[0].startswith("DELETE FROM")
    assert statements[1].startswith("INSERT INTO") and "SELECT" in statements[1]
    assert statements[2].startswith("DROP TABLE")


def test_publish_skips_serial_columns_so_the_live_table_generates_its_own():
    db = build_db()
    staging.publish(db, [CHUNKS], {"rag.data_clinical_chunks": 8}, "rag")
    insert = next(item for item in db.log if item.startswith("INSERT INTO") and "SELECT" in item)
    assert '"node_id", "text", "embedding"' in insert
    cursor_sql = next(item for item in db.log if "information_schema.columns" in item)
    assert "nextval" in cursor_sql


def test_failure_while_publishing_keeps_the_previous_revision():
    # The second table fails to copy, after the first table was already replaced inside the transaction.
    db = build_db(fail_on='INSERT INTO "rag"."data_clinical_chunks"')
    with pytest.raises(RuntimeError):
        staging.publish(db, [LABS, CHUNKS], {"trial.lab_results": 3, "rag.data_clinical_chunks": 8}, "rag")

    assert db.tables[q("trial", "lab_results")] == 10
    assert db.tables[q("rag", "data_clinical_chunks")] == 20
    assert q("trial", "lab_results__staging") in db.tables
    assert q("rag", "data_clinical_chunks__staging") in db.tables
    assert db.revisions == []
    assert db.log[-1] == "ROLLBACK"


def test_publish_without_a_staging_table_changes_nothing():
    db = build_db()
    del db.tables[q("rag", "data_clinical_chunks__staging")]
    with pytest.raises(staging.StagingError):
        staging.publish(db, [LABS, CHUNKS], {}, "rag")
    assert db.tables[q("trial", "lab_results")] == 10
    assert db.revisions == []


def test_first_publish_renames_staging_into_place():
    db = build_db()
    del db.tables[q("rag", "data_clinical_chunks")]
    staging.publish(db, [CHUNKS], {"rag.data_clinical_chunks": 8}, "rag")
    assert db.tables[q("rag", "data_clinical_chunks")] == 8
    assert q("rag", "data_clinical_chunks__staging") not in db.tables
    assert any("RENAME TO" in item for item in db.log)
    assert any("ALTER SEQUENCE IF EXISTS" in item for item in db.log)


def test_drop_staging_removes_only_staging_tables():
    db = build_db()
    staging.drop_staging(db, [LABS, CHUNKS])
    assert q("trial", "lab_results__staging") not in db.tables
    assert db.tables[q("trial", "lab_results")] == 10
    assert db.tables[q("rag", "data_clinical_chunks")] == 20


def test_drop_staging_is_safe_when_nothing_was_built():
    db = FakeDB({})
    staging.drop_staging(db, [LABS, CHUNKS])
    assert db.tables == {}


def run(steps, publish_fn=None, cleanup_fn=None):
    calls: list[str] = []

    def make(name, fail=False):
        def step():
            calls.append(name)
            if fail:
                raise RuntimeError(f"{name} failed")
        return step

    built = [(name, make(name, fail)) for name, fail in steps]
    code = staging.run_required_steps(
        built,
        publish_fn or (lambda: calls.append("publish")),
        cleanup_fn or (lambda: calls.append("cleanup")),
    )
    return code, calls


def test_all_steps_succeeding_publishes_and_exits_zero():
    code, calls = run([("load", False), ("fetch", False), ("index", False)])
    assert code == 0
    assert calls == ["load", "fetch", "index", "publish"]


def test_a_failed_step_stops_the_run_cleans_up_and_exits_nonzero():
    code, calls = run([("load", False), ("fetch", True), ("index", False)])
    assert code == 1
    assert calls == ["load", "fetch", "cleanup"]
    assert "publish" not in calls


def test_a_failed_publish_cleans_up_and_exits_nonzero():
    def failing_publish():
        raise staging.StagingError("copy failed")

    code, calls = run([("load", False)], publish_fn=failing_publish)
    assert code == 1
    assert calls == ["load", "cleanup"]


def test_a_failing_cleanup_does_not_hide_the_failure():
    def failing_cleanup():
        raise RuntimeError("database unreachable")

    code, calls = run([("load", True)], cleanup_fn=failing_cleanup)
    assert code == 1
