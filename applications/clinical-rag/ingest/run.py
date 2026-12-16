import logging
import sys
import time
from typing import Optional

import psycopg

from common.config import Settings, get_settings
from ingest.fetch_protocols import fetch_all_protocols
from ingest.index_docs import index_all_docs
from ingest.load_tables import _psycopg_dsn, ensure_live_tables, load_all_tables
from ingest.staging import STAGING_SUFFIX, StagedTable, drop_staging, publish, run_required_steps, verify_staged

logger = logging.getLogger(__name__)


def staged_tables(cfg: Settings) -> list[StagedTable]:
    """Every table the run builds and publishes: the trial tables and the vector index."""
    tables = [StagedTable(cfg.trial_schema, name) for name in cfg.trial_tables]
    # LlamaIndex PGVectorStore names the physical table `data_<table_name>`.
    tables.append(StagedTable(cfg.vector_schema, f"data_{cfg.vector_table}"))
    return tables


def run_pipeline(settings: Optional[Settings] = None) -> int:
    """Build staged tables and the staged index, then publish them together.

    Every step is required. Any failure removes the staging tables, keeps the previous
    revision live, and returns a non-zero exit code.
    """
    cfg = settings or get_settings()
    tables = staged_tables(cfg)
    dsn = _psycopg_dsn(cfg.writer_dsn())

    def fetch_required() -> None:
        stats = fetch_all_protocols(cfg)
        if stats["failed"]:
            raise RuntimeError(f"{stats['failed']} protocol download(s) failed")

    def publish_revision() -> None:
        with psycopg.connect(dsn, autocommit=True) as conn:
            counts = verify_staged(conn, tables, required={table.key for table in tables})
            publish(conn, tables, counts, cfg.vector_schema)
        logger.info("Published revision: %s", counts)

    def cleanup() -> None:
        with psycopg.connect(dsn, autocommit=True) as conn:
            drop_staging(conn, tables)

    steps = [
        ("prepare_live_tables", lambda: ensure_live_tables(cfg)),
        ("load_tables", lambda: load_all_tables(cfg, table_suffix=STAGING_SUFFIX)),
        ("fetch_protocols", fetch_required),
        ("index_docs", lambda: index_all_docs(cfg)),
    ]

    started = time.perf_counter()
    code = run_required_steps(steps, publish_revision, cleanup)
    logger.info("Ingest pipeline finished in %.2fs with exit code %d", time.perf_counter() - started, code)
    return code


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    return run_pipeline()


if __name__ == "__main__":
    sys.exit(main())
