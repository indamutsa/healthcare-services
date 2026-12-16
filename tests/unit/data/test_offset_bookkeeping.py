"""Offset bookkeeping for the Kafka consumer: commit only what was persisted."""

import importlib.util
from collections import namedtuple
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
MODULE_PATH = REPO_ROOT / "applications" / "kafka-consumer" / "offset_bookkeeping.py"


def _load():
    spec = importlib.util.spec_from_file_location("consumer_offset_bookkeeping", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bookkeeping = _load()

Record = namedtuple("Record", "offset")
Partition = namedtuple("Partition", "topic partition")

VITALS = Partition("patient-vitals", 0)
LABS = Partition("lab-results", 0)


def records(start, stop):
    return [Record(offset) for offset in range(start, stop)]


class Sink:
    """Records writes and commits; can be told to fail for chosen partitions."""

    def __init__(self, failing=()):
        self.failing = set(failing)
        self.written = []
        self.committed = {}

    def write(self, partition, batch):
        if partition in self.failing:
            raise OSError("object store unavailable")
        self.written.append((partition, [r.offset for r in batch]))

    def commit(self, partition, next_offset):
        self.committed[partition] = next_offset


def test_commit_is_last_persisted_offset_plus_one():
    pending, sink = bookkeeping.PendingOffsets(), Sink()
    pending.extend(VITALS, records(10, 15))

    pending.persist(VITALS, 1000, sink.write, sink.commit)

    assert sink.written == [(VITALS, [10, 11, 12, 13, 14])]
    assert sink.committed == {VITALS: 15}
    assert pending.records[VITALS] == []


def test_failed_write_commits_nothing_and_keeps_records():
    pending, sink = bookkeeping.PendingOffsets(), Sink(failing=[VITALS])
    pending.extend(VITALS, records(0, 3))

    with pytest.raises(OSError):
        pending.persist(VITALS, 1000, sink.write, sink.commit)

    assert sink.committed == {}
    assert [r.offset for r in pending.records[VITALS]] == [0, 1, 2]


def test_multi_topic_poll_with_one_failed_write_then_restart():
    pending = bookkeeping.PendingOffsets()
    pending.extend(VITALS, records(0, 4))
    pending.extend(LABS, records(100, 103))
    sink = Sink(failing=[LABS])

    # The flush loop in the consumer tries every partition and reports failures afterwards.
    failures = []
    for partition in (VITALS, LABS):
        try:
            pending.persist(partition, 1000, sink.write, sink.commit)
        except OSError:
            failures.append(partition)

    # Only the persisted partition advanced; the failed one is still fully pending.
    assert failures == [LABS]
    assert sink.committed == {VITALS: 4}
    assert [r.offset for r in pending.records[LABS]] == [100, 101, 102]

    # After the store recovers the same records are written and committed.
    sink.failing.clear()
    pending.persist(LABS, 1000, sink.write, sink.commit)
    assert sink.committed == {VITALS: 4, LABS: 103}


def test_limit_commits_only_the_written_prefix():
    pending, sink = bookkeeping.PendingOffsets(), Sink()
    pending.extend(VITALS, records(0, 5))

    pending.persist(VITALS, 2, sink.write, sink.commit)

    assert sink.committed == {VITALS: 2}
    assert [r.offset for r in pending.records[VITALS]] == [2, 3, 4]


def test_persist_with_nothing_pending_does_not_commit():
    pending, sink = bookkeeping.PendingOffsets(), Sink()
    pending.persist(VITALS, 10, sink.write, sink.commit)
    assert sink.written == [] and sink.committed == {}


def test_offsets_must_increase_within_a_partition():
    pending = bookkeeping.PendingOffsets()
    pending.extend(VITALS, records(5, 8))
    with pytest.raises(ValueError):
        pending.extend(VITALS, records(7, 9))


def test_discard_on_revoke_drops_only_that_partition():
    pending = bookkeeping.PendingOffsets()
    pending.extend(VITALS, records(0, 2))
    pending.extend(LABS, records(0, 2))

    pending.discard([VITALS])

    assert VITALS not in pending.records
    assert len(pending.records[LABS]) == 2


def offsets_of(groups):
    return [[r.offset for r in group] for group in groups]


def test_replay_skips_ranges_already_in_the_object_store():
    replay = records(0, 10)
    groups = bookkeeping.unpersisted_ranges(replay, [(0, 4)])
    assert offsets_of(groups) == [[5, 6, 7, 8, 9]]


def test_replay_writes_only_the_gaps_between_persisted_ranges():
    groups = bookkeeping.unpersisted_ranges(records(0, 10), [(3, 5)])
    assert offsets_of(groups) == [[0, 1, 2], [6, 7, 8, 9]]


def test_replay_of_fully_persisted_records_writes_nothing():
    assert offsets_of(bookkeeping.unpersisted_ranges(records(0, 5), [(0, 4)])) == []


def test_replay_with_nothing_persisted_writes_everything_once():
    assert offsets_of(bookkeeping.unpersisted_ranges(records(0, 3), [])) == [[0, 1, 2]]
