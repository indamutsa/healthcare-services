"""Consume clinical Kafka records and commit only after writing them to Bronze."""

import logging
import os
import signal
import time

from kafka import ConsumerRebalanceListener, KafkaConsumer
from kafka.structs import OffsetAndMetadata

from offset_bookkeeping import PendingOffsets
from s3_writer import S3Writer

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class ClinicalDataConsumer(ConsumerRebalanceListener):
    def __init__(self, bootstrap_servers, topics, group_id, s3_writer,
                 max_batch_size=1000, max_wait_seconds=30):
        if max_batch_size < 1 or max_wait_seconds < 1:
            raise ValueError("Batch size and wait time must be positive")

        self.pending = PendingOffsets()
        self.batch_start_times = {}
        self.max_batch_size = max_batch_size
        self.max_wait_seconds = max_wait_seconds
        self.s3_writer = s3_writer
        self.running = True
        self.consumer = KafkaConsumer(
            bootstrap_servers=bootstrap_servers,
            group_id=group_id,
            auto_offset_reset="earliest",
            enable_auto_commit=False,
            max_poll_records=max_batch_size,
        )
        self.consumer.subscribe(topics, listener=self)
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame):
        logger.info("Received signal %s", signum)
        self.running = False

    def on_partitions_revoked(self, partitions):
        # The next owner resumes from committed offsets, including unwritten records.
        self.pending.discard(partitions)
        for partition in partitions:
            self.batch_start_times.pop(partition, None)

    def on_partitions_assigned(self, partitions):
        pass

    def _commit(self, partition, next_offset):
        self.consumer.commit({partition: OffsetAndMetadata(next_offset, "")})

    def _flush_due_batches(self, force=False):
        failures = 0
        for partition, records in self.pending.records.items():
            started = self.batch_start_times.get(partition)
            expired = started is not None and time.monotonic() - started >= self.max_wait_seconds
            if not records or not (force or expired or len(records) >= self.max_batch_size):
                continue

            try:
                while self.pending.records[partition]:
                    self.pending.persist(
                        partition, self.max_batch_size, self.s3_writer.write_batch, self._commit
                    )
                self.batch_start_times.pop(partition, None)
            except Exception as exc:
                failures += 1
                logger.error("Flush failed for %s partition %s (%s)",
                             partition.topic, partition.partition, type(exc).__name__)

        if failures:
            raise RuntimeError(f"Failed to flush {failures} Kafka partitions")

    def run(self):
        try:
            while self.running:
                for partition, records in self.consumer.poll(timeout_ms=1000).items():
                    if records:
                        self.batch_start_times.setdefault(partition, time.monotonic())
                        self.pending.extend(partition, records)
                self._flush_due_batches()

            self._flush_due_batches(force=True)
        finally:
            self.consumer.close()


def main():
    writer = S3Writer(
        endpoint_url=os.getenv("S3_ENDPOINT"),
        access_key=os.getenv("S3_ACCESS_KEY") or os.getenv("MINIO_ACCESS_KEY"),
        secret_key=os.getenv("S3_SECRET_KEY") or os.getenv("MINIO_SECRET_KEY"),
        bucket=os.getenv("S3_BUCKET", "clinical-mlops"),
        prefix=os.getenv("S3_PREFIX", "raw/"),
    )
    consumer = ClinicalDataConsumer(
        bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
        group_id=os.getenv("KAFKA_GROUP_ID", "clinical-consumer-group"),
        topics=["patient-vitals", "lab-results", "medications", "adverse-events"],
        s3_writer=writer,
        max_batch_size=int(os.getenv("MAX_BATCH_SIZE", "1000")),
        max_wait_seconds=int(os.getenv("MAX_WAIT_SECONDS", "30")),
    )
    consumer.run()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        logger.error("Consumer stopped with an error (%s)", type(exc).__name__)
        raise SystemExit(1) from None
