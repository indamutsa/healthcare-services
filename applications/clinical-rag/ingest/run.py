import logging
import sys
import time
from typing import Callable, Optional

from common.config import Settings, get_settings
from ingest.fetch_protocols import fetch_all_protocols
from ingest.index_docs import index_all_docs
from ingest.load_tables import load_all_tables

logger = logging.getLogger(__name__)


def run_pipeline(settings: Optional[Settings] = None) -> int:
    """Run load_tables, fetch_protocols, and index_docs in order with timing logs."""
    cfg = settings or get_settings()
    steps: list[tuple[str, Callable[[Settings], object]]] = [
        ("load_tables", load_all_tables),
        ("fetch_protocols", fetch_all_protocols),
        ("index_docs", index_all_docs),
    ]

    pipeline_start = time.perf_counter()
    succeeded = 0
    results: list[tuple[str, str, float]] = []

    for step_name, step_fn in steps:
        step_start = time.perf_counter()
        logger.info("Starting ingest step: %s", step_name)
        try:
            output = step_fn(cfg)
            elapsed = time.perf_counter() - step_start
            succeeded += 1
            results.append((step_name, "OK", elapsed))
            logger.info("Completed ingest step '%s' in %.2fs (result=%s)", step_name, elapsed, output)
        except Exception as exc:
            elapsed = time.perf_counter() - step_start
            results.append((step_name, "FAILED", elapsed))
            logger.exception("Ingest step '%s' failed after %.2fs: %s", step_name, elapsed, exc)

    total_elapsed = time.perf_counter() - pipeline_start
    summary = ", ".join(f"{name}={status}({dur:.2f}s)" for name, status, dur in results)
    logger.info("Ingest pipeline finished in %.2fs: %s", total_elapsed, summary)

    return 0 if succeeded > 0 else 1


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    return run_pipeline()


if __name__ == "__main__":
    sys.exit(main())
