"""Readiness evaluation for the ingested trial tables and vector index."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Mapping


@dataclass(frozen=True)
class Revision:
    """The last completed ingest revision: when it finished and the row counts it published."""
    completed_at: datetime
    counts: Mapping[str, int]


def evaluate_readiness(
    revision: Revision | None,
    live_counts: Mapping[str, int],
    max_age: timedelta,
    now: datetime | None = None,
) -> list[str]:
    """Return the reasons the data is not ready. An empty list means ready."""
    problems: list[str] = []
    if revision is None:
        return ["No completed ingest revision is recorded."]

    current = now or datetime.now(timezone.utc)
    completed_at = revision.completed_at
    if completed_at.tzinfo is None:
        completed_at = completed_at.replace(tzinfo=timezone.utc)
    if current - completed_at > max_age:
        problems.append("The last ingest revision is older than the allowed age.")

    if not revision.counts:
        problems.append("The ingest revision records no tables.")
    for name, published in sorted(revision.counts.items()):
        live = live_counts.get(name)
        if live is None:
            problems.append(f"{name} is missing.")
        elif live == 0:
            problems.append(f"{name} has no rows.")
        elif live != published:
            problems.append(f"{name} has {live} rows but the revision published {published}.")
    return problems
