"""
Spark session configuration for feature engineering.
"""

import os
from pyspark.sql import SparkSession


def create_feature_engineering_spark(app_name: str = "FeatureEngineering") -> SparkSession:
    """
    Create a Spark session for feature engineering.

    S3 settings come from the environment only: S3_ENDPOINT (optional),
    S3_ACCESS_KEY and S3_SECRET_KEY (set together), S3_PATH_STYLE_ACCESS.

    Args:
        app_name: Application name for Spark

    Returns:
        Configured SparkSession
    """
    s3_endpoint = os.getenv("S3_ENDPOINT")
    s3_access_key = os.getenv("S3_ACCESS_KEY") or os.getenv("MINIO_ACCESS_KEY")
    s3_secret_key = os.getenv("S3_SECRET_KEY") or os.getenv("MINIO_SECRET_KEY")
    if bool(s3_access_key) != bool(s3_secret_key):
        raise ValueError("S3_ACCESS_KEY and S3_SECRET_KEY must be set together")

    builder = SparkSession.builder \
        .appName(app_name) \
        .config("spark.jars.packages", "org.apache.hadoop:hadoop-aws:3.3.4") \
        .config("spark.jars.ivy", "/tmp/.ivy2") \
        .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem") \
        .config("spark.sql.adaptive.enabled", "true") \
        .config("spark.sql.adaptive.coalescePartitions.enabled", "true") \
        .config("spark.sql.execution.arrow.pyspark.enabled", "true") \
        .config("spark.sql.session.timeZone", "UTC")

    if s3_endpoint:
        builder = builder \
            .config("spark.hadoop.fs.s3a.endpoint", s3_endpoint) \
            .config("spark.hadoop.fs.s3a.path.style.access",
                    os.getenv("S3_PATH_STYLE_ACCESS", "true")) \
            .config("spark.hadoop.fs.s3a.connection.ssl.enabled",
                    str(not s3_endpoint.startswith("http://")).lower())
    if s3_access_key:
        builder = builder \
            .config("spark.hadoop.fs.s3a.access.key", s3_access_key) \
            .config("spark.hadoop.fs.s3a.secret.key", s3_secret_key)

    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")

    print(f"[OK] Spark session created: {app_name}")
    print(f"  Spark version: {spark.version}")
    print(f"  S3 endpoint: {s3_endpoint or 'default'}")

    return spark


def path_exists(spark: SparkSession, path: str) -> bool:
    """Return True if a Hadoop path exists. Access and transport errors propagate."""
    jpath = spark._jvm.org.apache.hadoop.fs.Path(path)
    filesystem = jpath.getFileSystem(spark.sparkContext._jsc.hadoopConfiguration())
    return filesystem.exists(jpath)
