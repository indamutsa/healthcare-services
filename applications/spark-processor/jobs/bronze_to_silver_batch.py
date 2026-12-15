"""Write lab and medication Silver data one Bronze hour at a time."""

import os
import sys
import time
from datetime import datetime, timedelta, timezone

from pyspark.sql.functions import col, current_timestamp, lit, to_timestamp

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from transformations.standardization import standardize_lab_results, standardize_medications
from transformations.validation import validate_lab_results, validate_medications
from utils.s3_helper import build_s3_path, validate_s3_path
from utils.spark_session import create_spark_session

DATASETS = (
    ("lab_results", validate_lab_results, standardize_lab_results),
    ("medications", validate_medications, standardize_medications),
)


class BatchProcessor:
    def __init__(self, spark, s3_bucket):
        self.spark = spark
        self.s3_bucket = s3_bucket

    def process_hour(self, dataset, validate, standardize, date, hour):
        input_path = build_s3_path(self.s3_bucket, f"raw/{dataset}", date, hour)
        if not validate_s3_path(self.spark, input_path):
            print(f"No Bronze input for {dataset} {date} {hour}:00 UTC")
            return

        raw = self.spark.read.option("mode", "FAILFAST").json(input_path)
        records = raw.withColumn("timestamp", to_timestamp("timestamp")).dropDuplicates()
        validated = validate(records).cache()
        try:
            invalid_count = validated.filter(~col("is_valid")).count()
            print(f"Invalid rows for {dataset} {date} {hour}:00 UTC: {invalid_count}")
            clean = validated.filter(col("is_valid")).drop("is_valid", "validation_failure")
            output = (standardize(clean)
                      .withColumn("processed_at", current_timestamp())
                      .withColumn("processing_mode", lit("batch")))
            output_path = build_s3_path(self.s3_bucket, f"processed/{dataset}", date, hour)
            output.write.mode("overwrite").parquet(output_path)
            print(f"Wrote {dataset} {date} {hour}:00 UTC")
        finally:
            validated.unpersist()


def main():
    lookback_hours = int(os.getenv("PROCESS_HOURS", "1"))
    attempts = int(os.getenv("BATCH_MAX_ATTEMPTS", "3"))
    retry_seconds = float(os.getenv("BATCH_RETRY_SECONDS", "5"))
    if lookback_hours < 0 or attempts < 1 or retry_seconds < 0:
        raise ValueError("Invalid batch window or retry settings")

    configured_hour = os.getenv("PROCESS_END_HOUR")
    end = (datetime.strptime(configured_hour, "%Y-%m-%dT%H").replace(tzinfo=timezone.utc)
           if configured_hour else datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0))
    spark = create_spark_session("BatchProcessor")
    processor = BatchProcessor(spark, os.getenv("S3_BUCKET", "clinical-mlops"))
    failures = []
    try:
        for hours_ago in range(lookback_hours, -1, -1):
            current = end - timedelta(hours=hours_ago)
            date, hour = current.strftime("%Y-%m-%d"), current.strftime("%H")
            for dataset, validate, standardize in DATASETS:
                for attempt in range(1, attempts + 1):
                    try:
                        processor.process_hour(dataset, validate, standardize, date, hour)
                        break
                    except Exception as exc:
                        print(f"{dataset} {date} {hour}:00 UTC attempt {attempt}/{attempts} "
                              f"failed ({type(exc).__name__})")
                        if attempt < attempts:
                            time.sleep(retry_seconds)
                else:
                    failures.append(f"{dataset} {date} {hour}:00 UTC")
    finally:
        spark.stop()

    if failures:
        raise SystemExit("Failed Silver hours: " + ", ".join(failures))


if __name__ == "__main__":
    main()
