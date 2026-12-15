"""Track the ordered, uncommitted records delivered for each Kafka partition."""

from collections import defaultdict
from itertools import groupby


class PendingOffsets:
    def __init__(self):
        self.records = defaultdict(list)

    def extend(self, partition, records):
        pending = self.records[partition]
        for record in records:
            if pending and record.offset <= pending[-1].offset:
                raise ValueError("Kafka partition offsets must increase")
            pending.append(record)

    def persist(self, partition, limit, write, commit):
        """Commit the next offset only after the entire delivered prefix is durable."""
        batch = self.records[partition][:limit]
        if not batch:
            return
        write(partition, batch)
        commit(partition, batch[-1].offset + 1)
        self.records[partition] = self.records[partition][len(batch):]

    def discard(self, partitions):
        for partition in partitions:
            self.records.pop(partition, None)


def unpersisted_ranges(records, persisted_ranges):
    """Split a replay into consecutive groups of records still needing a write."""
    def already_persisted(record):
        return any(start <= record.offset <= end for start, end in persisted_ranges)

    for persisted, group in groupby(records, already_persisted):
        if not persisted:
            yield list(group)
