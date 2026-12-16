"""
Feature Store interface for dual storage (MinIO + Redis).
"""

import os
import redis
from typing import Dict, List
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.functions import col, row_number, sha2, struct, to_json
from pyspark.sql.window import Window

from features.online_update import UPDATE_IF_NEWER_LUA, UPDATED_AT_MS_FIELD, to_epoch_ms

# Columns that are never online features (labels and bookkeeping).
ONLINE_EXCLUDE_COLUMNS = [
    'patient_id', 'timestamp', 'processing_date', 'processed_at',
    'feature_version', 'adverse_event_24h', 'label_follow_up_complete'
]
ONLINE_WRITE_BATCH = 500


class FeatureStore:
    """
    Manage offline (MinIO/S3) and online (Redis) feature stores.
    """

    def __init__(self, config: Dict, spark: SparkSession):
        """
        Initialize feature store connections.

        Args:
            config: Feature store configuration
            spark: SparkSession for offline storage
        """
        self.config = config
        self.spark = spark

        # Offline store (MinIO/S3); ${S3_BUCKET} in the configured path comes from the environment
        self.offline_path = config['output']['offline_store']['path'].replace(
            "${S3_BUCKET}", os.getenv("S3_BUCKET", "clinical-mlops")
        )
        if '$' in self.offline_path:
            raise ValueError(f"Unresolved variable in offline store path: {self.offline_path}")
        self.offline_format = config['output']['offline_store']['format']
        self.partition_by = config['output']['offline_store']['partition_by']
        self.compression = config['output']['offline_store']['compression']

        # Online store (Redis); REDIS_HOST, REDIS_PORT and REDIS_PASSWORD override the config
        redis_host = os.getenv("REDIS_HOST") or config['output']['online_store']['host']
        redis_port = int(os.getenv("REDIS_PORT") or config['output']['online_store']['port'])
        self.redis_client = redis.Redis(
            host=redis_host,
            port=redis_port,
            password=os.getenv("REDIS_PASSWORD") or None,
            decode_responses=True
        )
        self._update_if_newer = self.redis_client.register_script(UPDATE_IF_NEWER_LUA)
        self.key_pattern = config['output']['online_store']['key_pattern']
        self.ttl_hours = config['output']['online_store']['ttl_hours']
        self.ttl_seconds = self.ttl_hours * 3600

        # Test connections
        try:
            self.redis_client.ping()
            print(f"[OK] Connected to Redis: {redis_host}:{redis_port}")
        except Exception as e:
            print(f"[FAIL] Failed to connect to Redis: {type(e).__name__}")
            raise

        print(f"[OK] Initialized FeatureStore")
        print(f"  Offline: {self.offline_path}")
        print(f"  Online: {redis_host}:{redis_port}")

    def write_offline(self, df: DataFrame, date: str):
        """
        Write features to offline store (MinIO/S3 Parquet).

        Args:
            df: Features DataFrame
            date: Partition date (YYYY-MM-DD)
        """
        print(f"\n{'='*60}")
        print("Writing to Offline Feature Store")
        print(f"{'='*60}")

        output_path = f"{self.offline_path}{self.partition_by}={date}/"

        try:
            # Write as Parquet with compression
            df.write \
                .mode("overwrite") \
                .format(self.offline_format) \
                .option("compression", self.compression) \
                .save(output_path)

            record_count = df.count()
            print(f"  [OK] Wrote {record_count:,} records to: {output_path}")

        except Exception as e:
            print(f"  [FAIL] Error writing to offline store: {e}")
            raise


    def update_online(self, df: DataFrame):
        """
        Update the online store (Redis) with the latest feature row per patient.

        One row per patient is selected (greatest timestamp, then a content hash as a
        deterministic tie-break) and written with a script that rejects the write when
        Redis already holds a newer feature set. Any failed write raises after the
        remaining batches have been attempted.

        Args:
            df: Features DataFrame with patient_id and timestamp columns
        """
        print(f"\n{'='*60}")
        print("Updating Online Feature Store")
        print(f"{'='*60}")

        feature_cols = [c for c in df.columns if c not in ONLINE_EXCLUDE_COLUMNS]
        print(f"  Feature columns: {len(feature_cols)}")

        latest_window = Window.partitionBy("patient_id").orderBy(
            col("timestamp").desc(),
            sha2(to_json(struct(*feature_cols)), 256).desc()
        )
        latest = df.where(col("timestamp").isNotNull()) \
            .withColumn("_latest_rank", row_number().over(latest_window)) \
            .where(col("_latest_rank") == 1) \
            .select("patient_id", "timestamp", *feature_cols) \
            .fillna(0)

        counts = {"updated": 0, "stale": 0, "errors": 0}
        pipe = self.redis_client.pipeline(transaction=False)
        queued = 0

        def flush(queued_writes: int):
            if not queued_writes:
                return
            try:
                outcomes = pipe.execute(raise_on_error=False)
            except redis.RedisError as e:
                print(f"    [FAIL] Redis batch failed: {type(e).__name__}")
                counts["errors"] += queued_writes
                return
            for outcome in outcomes:
                if isinstance(outcome, Exception):
                    counts["errors"] += 1
                elif int(outcome) == 1:
                    counts["updated"] += 1
                else:
                    counts["stale"] += 1

        # Stream rows instead of collecting every patient on the driver.
        for row in latest.toLocalIterator():
            features = {'updated_at': row['timestamp'].isoformat()}
            for col_name in feature_cols:
                value = row[col_name]
                if value is None or (isinstance(value, float) and value != value):
                    features[col_name] = 0
                elif isinstance(value, bool):
                    features[col_name] = 1 if value else 0
                elif isinstance(value, (int, float)):
                    features[col_name] = float(value)
                else:
                    features[col_name] = str(value)

            timestamp_ms = to_epoch_ms(row['timestamp'])
            args = [timestamp_ms, self.ttl_seconds, UPDATED_AT_MS_FIELD, timestamp_ms]
            for key, value in features.items():
                args.extend([key, value])

            redis_key = self.key_pattern.format(patient_id=row['patient_id'])
            self._update_if_newer(keys=[redis_key], args=args, client=pipe)
            queued += 1
            if queued >= ONLINE_WRITE_BATCH:
                flush(queued)
                queued = 0

        flush(queued)

        print(f"\n  [OK] Updated {counts['updated']:,} patients in Redis")
        if counts["stale"]:
            print(f"  [INFO] Kept newer existing features for {counts['stale']:,} patients")
        if counts["errors"]:
            raise RuntimeError(f"{counts['errors']} online feature writes failed")

    def read_offline(self, date_range: List[str]) -> DataFrame:
        """
        Read features from offline store for given date range.

        Args:
            date_range: List of dates (YYYY-MM-DD)

        Returns:
            DataFrame with features
        """
        print(f"\n{'='*60}")
        print("Reading from Offline Feature Store")
        print(f"{'='*60}")

        paths = [f"{self.offline_path}{self.partition_by}={date}/" for date in date_range]

        print(f"  Reading {len(paths)} partitions...")

        try:
            df = self.spark.read.parquet(*paths)
            record_count = df.count()
            print(f"  [OK] Read {record_count:,} records")
            return df
        except Exception as e:
            print(f"  [FAIL] Error reading from offline store: {e}")
            raise

    def get_online_features(self, patient_id: str) -> Dict:
        """
        Retrieve features for a patient from online store.

        Args:
            patient_id: Patient identifier

        Returns:
            Dictionary of features
        """
        redis_key = self.key_pattern.format(patient_id=patient_id)

        try:
            features = self.redis_client.hgetall(redis_key)

            if features:
                # Convert string values back to appropriate types
                for key, value in features.items():
                    if key != 'updated_at':
                        try:
                            features[key] = float(value) if value != 'None' else None
                        except ValueError:
                            pass  # Keep as string

                return features
            else:
                return {}

        except redis.RedisError as e:
            print(f"[FAIL] Error retrieving online features: {type(e).__name__}")
            return {}

    def get_online_stats(self) -> Dict:
        """
        Get statistics about online feature store.

        Returns:
            Dictionary with stats
        """
        pattern = self.key_pattern.replace("{patient_id}", "*")
        keys = self.redis_client.keys(pattern)

        return {
            "total_patients": len(keys),
            "pattern": pattern,
            "sample_keys": keys[:5] if keys else []
        }
