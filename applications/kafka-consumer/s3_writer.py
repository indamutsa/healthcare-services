"""Persist Kafka offset ranges as newline-delimited JSON in Bronze."""

import json
import logging
import re
from datetime import datetime, timezone
from itertools import groupby

import boto3
from botocore.exceptions import ClientError

from offset_bookkeeping import unpersisted_ranges

logger = logging.getLogger(__name__)
OFFSET_FILE = re.compile(r"([0-9]+)-([0-9]+)\.json")


def kafka_hour(record):
    if record.timestamp is None or record.timestamp < 0:
        raise ValueError("Kafka record has no stable timestamp for Bronze partitioning")
    return datetime.fromtimestamp(record.timestamp / 1000, tz=timezone.utc).strftime(
        "date=%Y-%m-%d/hour=%H/"
    )


class S3Writer:
    def __init__(self, endpoint_url, access_key, secret_key, bucket, prefix="raw/"):
        if bool(access_key) != bool(secret_key):
            raise ValueError("S3 access and secret keys must be set together")
        self.bucket = bucket
        self.prefix = prefix.rstrip("/") + "/"
        self.s3_client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )
        self._ensure_bucket_exists()

    def _ensure_bucket_exists(self):
        try:
            self.s3_client.head_bucket(Bucket=self.bucket)
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "404":
                raise
            self.s3_client.create_bucket(Bucket=self.bucket)

    def _persisted_ranges(self, prefix):
        paginator = self.s3_client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
            for entry in page.get("Contents", []):
                match = OFFSET_FILE.fullmatch(entry["Key"][len(prefix):])
                if match:
                    yield int(match[1]), int(match[2])

    def write_batch(self, partition, records):
        topic = partition.topic.replace("-", "_")
        for hour, group in groupby(records, kafka_hour):
            prefix = f"{self.prefix}{topic}/{hour}partition-{partition.partition}-"
            persisted = list(self._persisted_ranges(prefix))
            for batch in unpersisted_ranges(group, persisted):
                key = f"{prefix}{batch[0].offset}-{batch[-1].offset}.json"
                # Fail before committing a malformed message. Compact JSON keeps one record per line.
                messages = [json.loads(record.value) for record in batch]
                if not all(isinstance(message, dict) for message in messages):
                    raise ValueError("Kafka values must be JSON objects")
                body = "\n".join(json.dumps(message) for message in messages)
                self.s3_client.put_object(
                    Bucket=self.bucket,
                    Key=key,
                    Body=body.encode("utf-8"),
                    ContentType="application/x-ndjson",
                )
                logger.info("Wrote %s records to %s", len(batch), key)
