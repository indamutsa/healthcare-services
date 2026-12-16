"""Staged publishing for the trial tables and the vector index.

Each ingest run builds new `<table>__staging` tables, validates them, and only then replaces
the live contents inside one transaction. A failure at any point leaves the previous revision
in place. Standard library only: statements are plain strings and the connection is any
psycopg-style object, so the logic can be tested with a fake connection.
"""
import json
import logging
from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass

logger = logging.getLogger(__name__)

STAGING_SUFFIX = "__staging"
REVISION_TABLE = "ingest_revision"


class StagingError(RuntimeError):
    """A staged table is missing, empty, or cannot be published."""


@dataclass(frozen=True)
class StagedTable:
    schema: str
    live: str

    @property
    def staging(self) -> str:
        return f"{self.live}{STAGING_SUFFIX}"

    @property
    def key(self) -> str:
        return f"{self.schema}.{self.live}"


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def qualified(schema: str, table: str) -> str:
    return f"{quote_ident(schema)}.{quote_ident(table)}"


def _exists(cur, schema: str, table: str) -> bool:
    cur.execute("SELECT to_regclass(%s)", (qualified(schema, table),))
    row = cur.fetchone()
    return row is not None and row[0] is not None


def _copy_columns(cur, schema: str, table: str) -> list[str]:
    """Insertable columns of a table, leaving out serial columns that the live table generates itself."""
    cur.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = %s AND table_name = %s "
        "AND (column_default IS NULL OR column_default NOT LIKE 'nextval(%%') "
        "ORDER BY ordinal_position",
        (schema, table),
    )
    return [row[0] for row in cur.fetchall()]


def _promote_first_revision(cur, table: StagedTable) -> None:
    """Rename a staging table into place when no live table exists yet, and give its objects live names."""
    schema = quote_ident(table.schema)
    cur.execute(f"ALTER TABLE {qualified(table.schema, table.staging)} RENAME TO {quote_ident(table.live)}")
    cur.execute("SELECT indexname FROM pg_indexes WHERE schemaname = %s AND tablename = %s", (table.schema, table.live))
    for (index_name,) in cur.fetchall():
        if index_name.startswith(table.staging):
            renamed = table.live + index_name[len(table.staging):]
            cur.execute(f"ALTER INDEX {schema}.{quote_ident(index_name)} RENAME TO {quote_ident(renamed)}")
    cur.execute(
        f"ALTER SEQUENCE IF EXISTS {schema}.{quote_ident(table.staging + '_id_seq')} "
        f"RENAME TO {quote_ident(table.live + '_id_seq')}"
    )


def drop_staging(conn, tables: Iterable[StagedTable]) -> None:
    """Remove staging tables. Safe to call when some or all of them do not exist."""
    with conn.transaction():
        with conn.cursor() as cur:
            for table in tables:
                cur.execute(f"DROP TABLE IF EXISTS {qualified(table.schema, table.staging)}")


def count_rows(cur, schema: str, table: str) -> int:
    cur.execute(f"SELECT count(*) FROM {qualified(schema, table)}")
    return int(cur.fetchone()[0])


def verify_staged(conn, tables: Sequence[StagedTable], required: Collection[str]) -> dict[str, int]:
    """Return staged row counts keyed by `schema.table`. Raise if a staged table is missing or a required one is empty."""
    counts: dict[str, int] = {}
    with conn.cursor() as cur:
        for table in tables:
            if not _exists(cur, table.schema, table.staging):
                raise StagingError(f"Staging table {table.schema}.{table.staging} was not built")
            counts[table.key] = count_rows(cur, table.schema, table.staging)
    empty = sorted(key for key, count in counts.items() if count == 0 and key in required)
    if empty:
        raise StagingError(f"Required staging tables have no rows: {', '.join(empty)}")
    return counts


def publish(conn, tables: Sequence[StagedTable], counts: dict[str, int], revision_schema: str) -> None:
    """Replace each live table's contents with its staging table and record the revision, atomically.

    A table with no live counterpart yet is renamed into place. Any error rolls the whole
    transaction back, which keeps the previous revision readable throughout.
    """
    with conn.transaction():
        with conn.cursor() as cur:
            for table in tables:
                if not _exists(cur, table.schema, table.staging):
                    raise StagingError(f"Staging table {table.schema}.{table.staging} is missing")
                if not _exists(cur, table.schema, table.live):
                    _promote_first_revision(cur, table)
                    continue
                columns = _copy_columns(cur, table.schema, table.staging)
                if not columns:
                    raise StagingError(f"Staging table {table.schema}.{table.staging} has no columns")
                column_list = ", ".join(quote_ident(column) for column in columns)
                live = qualified(table.schema, table.live)
                cur.execute(f"DELETE FROM {live}")
                cur.execute(
                    f"INSERT INTO {live} ({column_list}) "
                    f"SELECT {column_list} FROM {qualified(table.schema, table.staging)}"
                )
                cur.execute(f"DROP TABLE {qualified(table.schema, table.staging)}")

            revision = qualified(revision_schema, REVISION_TABLE)
            cur.execute(
                f"CREATE TABLE IF NOT EXISTS {revision} ("
                "revision_id BIGSERIAL PRIMARY KEY, "
                "completed_at TIMESTAMPTZ NOT NULL DEFAULT now(), "
                "table_counts JSONB NOT NULL)"
            )
            cur.execute(f"INSERT INTO {revision} (table_counts) VALUES (%s::jsonb)", (json.dumps(counts, sort_keys=True),))


def run_required_steps(
    steps: Sequence[tuple[str, Callable[[], object]]],
    publish_revision: Callable[[], object],
    cleanup: Callable[[], object],
) -> int:
    """Run every step, then publish. Return 0 only when all of them succeed.

    The first failure stops the run, removes staging tables, and leaves the live revision untouched.
    """
    try:
        for name, step in steps:
            logger.info("Starting ingest step: %s", name)
            step()
            logger.info("Completed ingest step: %s", name)
        logger.info("Publishing staged revision")
        publish_revision()
    except Exception:
        logger.exception("Ingest failed; the previous revision stays live")
        try:
            cleanup()
        except Exception:
            logger.exception("Staging cleanup failed")
        return 1
    return 0
