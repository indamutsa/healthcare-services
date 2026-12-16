"""Create Spark sessions using one environment-backed S3A configuration."""

import os

from pyspark.sql import SparkSession


def create_spark_session(app_name: str = "ClinicalMLOps") -> SparkSession:
    endpoint = os.getenv("S3_ENDPOINT")
    access_key = os.getenv("S3_ACCESS_KEY")
    secret_key = os.getenv("S3_SECRET_KEY")
    if bool(access_key) != bool(secret_key):
        raise ValueError("S3_ACCESS_KEY and S3_SECRET_KEY must be set together")

    builder = (SparkSession.builder.appName(app_name)
               .config("spark.sql.session.timeZone", "UTC")
               .config("spark.sql.adaptive.enabled", "true")
               .config("spark.sql.parquet.compression.codec", "snappy")
               .config("spark.sql.shuffle.partitions", "10"))
    if endpoint:
        builder = (builder.config("spark.hadoop.fs.s3a.endpoint", endpoint)
                   .config("spark.hadoop.fs.s3a.path.style.access",
                           os.getenv("S3_PATH_STYLE_ACCESS", "true"))
                   .config("spark.hadoop.fs.s3a.connection.ssl.enabled",
                           str(not endpoint.startswith("http://")).lower()))
    if access_key:
        builder = (builder.config("spark.hadoop.fs.s3a.access.key", access_key)
                   .config("spark.hadoop.fs.s3a.secret.key", secret_key))

    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark
