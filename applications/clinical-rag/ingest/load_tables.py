from dataclasses import dataclass
from datetime import date, datetime, timezone
import io
import logging
import math
import re
from typing import Any, Iterable, Optional

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError
import psycopg
from psycopg import sql
import pyarrow.parquet as pq

from common.config import Settings, get_settings

logger = logging.getLogger(__name__)

_PARTITION_DATE_RE = re.compile(r"(?:^|/)(?:date|processing_date)=(\d{4}-\d{2}-\d{2})(?:/|$)")


@dataclass(frozen=True)
class ColumnSpec:
    name: str
    pg_type: str
    comment: str


@dataclass(frozen=True)
class DatasetSpec:
    name: str
    table_comment: str
    columns: tuple[ColumnSpec, ...]
    fallback_timestamp_col: str = "timestamp"


# Schemas match applications/spark-processor/jobs/bronze_to_silver_batch.py
# and bronze_to_silver_streaming.py (plus standardization.py).
DATASET_SPECS: dict[str, DatasetSpec] = {
    "lab_results": DatasetSpec(
        name="lab_results",
        table_comment=(
            "Clinical trial laboratory test results from the silver batch layer; "
            "one row per deduplicated patient lab measurement."
        ),
        columns=(
            ColumnSpec("patient_id", "TEXT", "Unique clinical trial participant identifier (e.g., PT00001)."),
            ColumnSpec("timestamp", "TIMESTAMPTZ", "UTC timestamp when the lab result was recorded."),
            ColumnSpec(
                "test_name",
                "TEXT",
                "Standardized uppercase lab test name (e.g., ALT, AST, CREATININE, GLUCOSE, HEMOGLOBIN, PLATELETS, WBC, BUN).",
            ),
            ColumnSpec("value", "DOUBLE PRECISION", "Numeric laboratory test measurement value."),
            ColumnSpec("unit", "TEXT", "Measurement unit for value (e.g., U/L, mg/dL, g/dL, 10^3/uL)."),
            ColumnSpec("reference_range", "TEXT", "Normal reference range formatted as low-high (e.g., 7-56)."),
            ColumnSpec("lab_id", "TEXT", "Laboratory order or facility identifier (e.g., LAB123)."),
            ColumnSpec("performing_lab", "TEXT", "Name of the laboratory organization that ran the test."),
            ColumnSpec("trial_site", "TEXT", "Clinical trial site location where the participant is enrolled."),
            ColumnSpec("processing_date", "DATE", "Calendar date derived from the lab timestamp during silver processing."),
            ColumnSpec("processing_hour", "INTEGER", "Hour of day (0-23) derived from the lab timestamp."),
            ColumnSpec("processed_at", "TIMESTAMPTZ", "UTC timestamp when the Spark batch job wrote the silver record."),
            ColumnSpec("processing_mode", "TEXT", "Spark processing mode that produced the record (batch)."),
            ColumnSpec("date", "DATE", "Partition date (YYYY-MM-DD) from the silver parquet directory."),
        ),
    ),
    "medications": DatasetSpec(
        name="medications",
        table_comment=(
            "Clinical trial medication administration records from the silver batch layer; "
            "one row per administered dose."
        ),
        columns=(
            ColumnSpec("patient_id", "TEXT", "Unique clinical trial participant identifier (e.g., PT00001)."),
            ColumnSpec("timestamp", "TIMESTAMPTZ", "UTC timestamp when the medication was administered."),
            ColumnSpec(
                "drug_name",
                "TEXT",
                "Standardized uppercase medication name (e.g., METFORMIN, LISINOPRIL, ATORVASTATIN, ASPIRIN).",
            ),
            ColumnSpec("dosage", "DOUBLE PRECISION", "Numeric dose quantity administered."),
            ColumnSpec("unit", "TEXT", "Unit for dosage (e.g., mg, mcg)."),
            ColumnSpec(
                "route",
                "TEXT",
                "Standardized uppercase administration route (e.g., ORAL, IV, SUBCUTANEOUS, INTRAMUSCULAR).",
            ),
            ColumnSpec("frequency", "TEXT", "Dosing schedule code (e.g., QD once daily, BID twice daily)."),
            ColumnSpec("administered_by", "TEXT", "Name of the clinician who administered the medication."),
            ColumnSpec("trial_site", "TEXT", "Clinical trial site location where the participant is enrolled."),
            ColumnSpec("trial_arm", "TEXT", "Assigned study arm for the participant (treatment or control)."),
            ColumnSpec("processing_date", "DATE", "Calendar date derived from the medication timestamp."),
            ColumnSpec("processing_hour", "INTEGER", "Hour of day (0-23) derived from the medication timestamp."),
            ColumnSpec("processed_at", "TIMESTAMPTZ", "UTC timestamp when the Spark batch job wrote the silver record."),
            ColumnSpec("processing_mode", "TEXT", "Spark processing mode that produced the record (batch)."),
            ColumnSpec("date", "DATE", "Partition date (YYYY-MM-DD) from the silver parquet directory."),
        ),
    ),
    "patient_vitals_stream": DatasetSpec(
        name="patient_vitals_stream",
        table_comment=(
            "Real-time patient vital signs from the silver streaming layer, enriched with "
            "derived hemodynamic metrics and clinical abnormality flags."
        ),
        columns=(
            ColumnSpec("patient_id", "TEXT", "Unique clinical trial participant identifier (e.g., PT00001)."),
            ColumnSpec("timestamp", "TIMESTAMPTZ", "UTC timestamp when the vital signs measurement was captured."),
            ColumnSpec("heart_rate", "INTEGER", "Heart rate in beats per minute (validated 40-200 bpm)."),
            ColumnSpec("blood_pressure_systolic", "INTEGER", "Systolic blood pressure in mmHg (validated 60-250 mmHg)."),
            ColumnSpec("blood_pressure_diastolic", "INTEGER", "Diastolic blood pressure in mmHg (validated 40-150 mmHg)."),
            ColumnSpec("temperature", "DOUBLE PRECISION", "Body temperature in degrees Celsius (validated 35.0-42.0 C)."),
            ColumnSpec("spo2", "INTEGER", "Peripheral oxygen saturation percentage (validated 70-100%)."),
            ColumnSpec(
                "source",
                "TEXT",
                "Standardized uppercase measurement source (e.g., BEDSIDE_MONITOR, ICU_MONITOR, TELEMETRY, MANUAL_ENTRY).",
            ),
            ColumnSpec("trial_site", "TEXT", "Clinical trial site location where the participant is enrolled."),
            ColumnSpec("trial_arm", "TEXT", "Assigned study arm for the participant (treatment or control)."),
            ColumnSpec("kafka_timestamp", "TIMESTAMPTZ", "UTC timestamp when the event was ingested by Kafka."),
            ColumnSpec("pulse_pressure", "INTEGER", "Derived pulse pressure in mmHg (systolic minus diastolic)."),
            ColumnSpec(
                "mean_arterial_pressure",
                "DOUBLE PRECISION",
                "Derived mean arterial pressure (MAP) in mmHg: (systolic + 2 * diastolic) / 3.",
            ),
            ColumnSpec("is_tachycardia", "BOOLEAN", "True when heart_rate exceeds 100 bpm."),
            ColumnSpec("is_bradycardia", "BOOLEAN", "True when heart_rate is below 60 bpm."),
            ColumnSpec("is_hypertensive", "BOOLEAN", "True when systolic BP >= 140 mmHg or diastolic BP >= 90 mmHg."),
            ColumnSpec("is_hypotensive", "BOOLEAN", "True when systolic BP < 90 mmHg or diastolic BP < 60 mmHg."),
            ColumnSpec("is_febrile", "BOOLEAN", "True when body temperature >= 38.0 C."),
            ColumnSpec("is_hypothermic", "BOOLEAN", "True when body temperature < 36.0 C."),
            ColumnSpec("is_hypoxic", "BOOLEAN", "True when oxygen saturation spo2 < 95%."),
            ColumnSpec("processing_hour", "INTEGER", "Hour of day (0-23) derived from the vitals timestamp."),
            ColumnSpec("processed_at", "TIMESTAMPTZ", "UTC timestamp when the Spark streaming job wrote the silver record."),
            ColumnSpec("processing_mode", "TEXT", "Spark processing mode that produced the record (streaming)."),
            ColumnSpec("date", "DATE", "Partition date (YYYY-MM-DD) from the processing_date partition directory."),
        ),
    ),
    "adverse_events_stream": DatasetSpec(
        name="adverse_events_stream",
        table_comment=(
            "Real-time clinical trial adverse event safety reports from the silver streaming layer "
            "with standardized event categories and numeric severity grades."
        ),
        fallback_timestamp_col="event_timestamp",
        columns=(
            ColumnSpec("patient_id", "TEXT", "Unique clinical trial participant identifier (e.g., PT00001)."),
            ColumnSpec("event_timestamp", "TIMESTAMPTZ", "UTC timestamp when the adverse event occurred."),
            ColumnSpec(
                "event_type",
                "TEXT",
                "Standardized uppercase adverse event category (e.g., LIVER_TOXICITY, KIDNEY_DYSFUNCTION, ARRHYTHMIA).",
            ),
            ColumnSpec("severity", "TEXT", "Categorical severity grade (grade_1 mild through grade_4 life-threatening)."),
            ColumnSpec("reported_by", "TEXT", "Name of the clinician who reported the adverse event."),
            ColumnSpec("report_timestamp", "TIMESTAMPTZ", "UTC timestamp when the adverse event report was submitted."),
            ColumnSpec("trial_site", "TEXT", "Clinical trial site location where the participant is enrolled."),
            ColumnSpec("trial_arm", "TEXT", "Assigned study arm for the participant (treatment or control)."),
            ColumnSpec("description", "TEXT", "Free-text clinical description of the adverse event."),
            ColumnSpec("kafka_timestamp", "TIMESTAMPTZ", "UTC timestamp when the event was ingested by Kafka."),
            ColumnSpec("processing_hour", "INTEGER", "Hour of day (0-23) derived from event_timestamp."),
            ColumnSpec("severity_numeric", "INTEGER", "Numeric severity grade (1 for grade_1 through 4 for grade_4, 0 if unknown)."),
            ColumnSpec("processed_at", "TIMESTAMPTZ", "UTC timestamp when the Spark streaming job wrote the silver record."),
            ColumnSpec("processing_mode", "TEXT", "Spark processing mode that produced the record (streaming)."),
            ColumnSpec("date", "DATE", "Partition date (YYYY-MM-DD) from the processing_date partition directory."),
        ),
    ),
}


def _psycopg_dsn(sqlalchemy_dsn: str) -> str:
    return sqlalchemy_dsn.replace("postgresql+psycopg://", "postgresql://", 1)


def _create_s3_client(settings: Settings):
    if not settings.minio_access_key or not settings.minio_secret_key:
        raise ValueError("MINIO_ACCESS_KEY and MINIO_SECRET_KEY must be set")
    return boto3.client(
        "s3",
        endpoint_url=settings.minio_endpoint,
        aws_access_key_id=settings.minio_access_key,
        aws_secret_access_key=settings.minio_secret_key,
        config=BotoConfig(
            signature_version="s3v4",
            connect_timeout=int(settings.http_timeout_seconds),
            read_timeout=int(settings.http_timeout_seconds),
        ),
    )


def _list_parquet_keys(s3_client, bucket: str, prefix: str) -> list[str]:
    paginator = s3_client.get_paginator("list_objects_v2")
    keys: list[str] = []
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if key.endswith(".parquet") and "/_spark_metadata/" not in key:
                keys.append(key)
    keys.sort()
    return keys


def _parse_partition_date(key: str) -> Optional[date]:
    match = _PARTITION_DATE_RE.search(key)
    if not match:
        return None
    return date.fromisoformat(match.group(1))


def _coerce_value(value: Any, pg_type: str) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None

    if pg_type == "TIMESTAMPTZ":
        if isinstance(value, datetime):
            return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
        if isinstance(value, str):
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)
        return value

    if pg_type == "DATE":
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            return date.fromisoformat(value[:10])
        return value

    if pg_type == "INTEGER":
        return int(value)

    if pg_type == "DOUBLE PRECISION":
        return float(value)

    if pg_type == "BOOLEAN":
        return bool(value)

    return str(value)


def _iter_parquet_rows(
    s3_client,
    bucket: str,
    keys: list[str],
    spec: DatasetSpec,
) -> Iterable[tuple[Any, ...]]:
    for key in keys:
        partition_date = _parse_partition_date(key)
        response = s3_client.get_object(Bucket=bucket, Key=key)
        body = response["Body"].read()
        if not body:
            continue

        table = pq.read_table(io.BytesIO(body))
        if table.num_rows == 0:
            continue

        columns_dict = table.to_pydict()
        for row_idx in range(table.num_rows):
            row_values: list[Any] = []
            for col_spec in spec.columns:
                if col_spec.name == "date":
                    raw_val: Any = partition_date
                    if raw_val is None and "date" in columns_dict:
                        raw_val = columns_dict["date"][row_idx]
                    if raw_val is None and "processing_date" in columns_dict:
                        raw_val = columns_dict["processing_date"][row_idx]
                    if raw_val is None and spec.fallback_timestamp_col in columns_dict:
                        raw_val = columns_dict[spec.fallback_timestamp_col][row_idx]
                    row_values.append(_coerce_value(raw_val, col_spec.pg_type))
                elif col_spec.name in columns_dict:
                    row_values.append(_coerce_value(columns_dict[col_spec.name][row_idx], col_spec.pg_type))
                else:
                    row_values.append(None)
            yield tuple(row_values)


def _create_table_and_comments(
    cur: psycopg.Cursor, schema: str, spec: DatasetSpec, table_name: Optional[str] = None,
) -> None:
    table_name = table_name or spec.name
    col_defs = [
        sql.SQL("{} {}").format(sql.Identifier(col.name), sql.SQL(col.pg_type))
        for col in spec.columns
    ]
    cur.execute(
        sql.SQL("CREATE TABLE IF NOT EXISTS {}.{} ({})").format(
            sql.Identifier(schema),
            sql.Identifier(table_name),
            sql.SQL(", ").join(col_defs),
        )
    )
    cur.execute(
        sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {}.{} ({}, {})").format(
            sql.Identifier(f"idx_{table_name}_patient_date"),
            sql.Identifier(schema),
            sql.Identifier(table_name),
            sql.Identifier("patient_id"),
            sql.Identifier("date"),
        )
    )
    cur.execute(
        sql.SQL("COMMENT ON TABLE {}.{} IS {}").format(
            sql.Identifier(schema),
            sql.Identifier(table_name),
            sql.Literal(spec.table_comment),
        )
    )
    for col in spec.columns:
        cur.execute(
            sql.SQL("COMMENT ON COLUMN {}.{}.{} IS {}").format(
                sql.Identifier(schema),
                sql.Identifier(table_name),
                sql.Identifier(col.name),
                sql.Literal(col.comment),
            )
        )


def ensure_live_tables(settings: Optional[Settings] = None) -> None:
    """Create any missing live trial table and refresh its comments, so a staged revision can be published into it."""
    cfg = settings or get_settings()
    with psycopg.connect(_psycopg_dsn(cfg.writer_dsn()), autocommit=True) as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                for dataset_name in cfg.trial_tables:
                    spec = DATASET_SPECS.get(dataset_name)
                    if spec is not None:
                        _create_table_and_comments(cur, cfg.trial_schema, spec)


def _replace_table_contents(
    conn: psycopg.Connection,
    schema: str,
    spec: DatasetSpec,
    rows: Iterable[tuple[Any, ...]],
    table_suffix: str = "",
) -> int:
    """Load rows into `<table><suffix>`. With a suffix the table is rebuilt from scratch; without one it is truncated."""
    table_name = f"{spec.name}{table_suffix}"
    col_idents = sql.SQL(", ").join(sql.Identifier(col.name) for col in spec.columns)
    row_count = 0

    with conn.transaction():
        with conn.cursor() as cur:
            if table_suffix:
                cur.execute(
                    sql.SQL("DROP TABLE IF EXISTS {}.{}").format(sql.Identifier(schema), sql.Identifier(table_name))
                )
            _create_table_and_comments(cur, schema, spec, table_name)
            if not table_suffix:
                cur.execute(
                    sql.SQL("TRUNCATE TABLE {}.{}").format(
                        sql.Identifier(schema),
                        sql.Identifier(table_name),
                    )
                )
            copy_stmt = sql.SQL("COPY {}.{} ({}) FROM STDIN").format(
                sql.Identifier(schema),
                sql.Identifier(table_name),
                col_idents,
            )
            with cur.copy(copy_stmt) as copy:
                for row in rows:
                    copy.write_row(row)
                    row_count += 1

    return row_count


def load_all_tables(settings: Optional[Settings] = None, table_suffix: str = "") -> dict[str, int]:
    """Load all discovered silver parquet datasets from MinIO into PostgreSQL.

    With `table_suffix` the data goes to staging tables and a missing dataset is an error,
    so a partial refresh cannot be published.
    """
    cfg = settings or get_settings()
    strict = bool(table_suffix)
    s3_client = _create_s3_client(cfg)
    base_prefix = cfg.minio_processed_prefix.strip("/")
    loaded_counts: dict[str, int] = {}

    with psycopg.connect(_psycopg_dsn(cfg.writer_dsn()), autocommit=True) as conn:
        for dataset_name in cfg.trial_tables:
            spec = DATASET_SPECS.get(dataset_name)
            if spec is None:
                logger.warning("No schema definition registered for dataset '%s'; skipping", dataset_name)
                continue

            dataset_prefix = f"{base_prefix}/{dataset_name}/" if base_prefix else f"{dataset_name}/"
            try:
                parquet_keys = _list_parquet_keys(s3_client, cfg.minio_bucket, dataset_prefix)
            except ClientError as exc:
                error_code = exc.response.get("Error", {}).get("Code", "")
                if error_code in {"NoSuchBucket", "NoSuchKey", "404"} and not strict:
                    logger.warning(
                        "Bucket or prefix missing for dataset '%s' (s3://%s/%s): %s; skipping",
                        dataset_name,
                        cfg.minio_bucket,
                        dataset_prefix,
                        error_code,
                    )
                    continue
                raise

            if not parquet_keys and strict:
                raise RuntimeError(
                    f"No parquet files found for dataset '{dataset_name}' at s3://{cfg.minio_bucket}/{dataset_prefix}"
                )
            if not parquet_keys:
                logger.warning(
                    "No parquet files found for dataset '%s' at s3://%s/%s; skipping",
                    dataset_name,
                    cfg.minio_bucket,
                    dataset_prefix,
                )
                continue

            rows = _iter_parquet_rows(s3_client, cfg.minio_bucket, parquet_keys, spec)
            count = _replace_table_contents(conn, cfg.trial_schema, spec, rows, table_suffix)
            loaded_counts[dataset_name] = count
            logger.info(
                "Loaded %d rows into %s.%s from %d parquet file(s)",
                count,
                cfg.trial_schema,
                dataset_name,
                len(parquet_keys),
            )

    if not loaded_counts:
        logger.warning(
            "No silver datasets were loaded from s3://%s/%s",
            cfg.minio_bucket,
            base_prefix,
        )

    return loaded_counts


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    load_all_tables()
