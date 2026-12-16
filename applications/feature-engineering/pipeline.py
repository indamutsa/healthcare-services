"""
Feature Engineering Pipeline - Main Orchestration.
"""

import os
import sys
import yaml
from datetime import datetime, timedelta, timezone
from pyspark.sql.functions import coalesce, col, current_timestamp, expr, lit, when

# Import utilities
from utils.spark_session import create_feature_engineering_spark, path_exists
from utils.feature_metadata import FeatureMetadata

# Import feature generators
from features import (
    TemporalFeatureGenerator,
    LabFeatureGenerator,
    MedicationFeatureGenerator,
    PatientContextGenerator,
    DerivedFeatureGenerator
)

# Import feature store
from feature_store import FeatureStore


class FeatureEngineeringPipeline:
    """
    Main feature engineering pipeline orchestrator.
    """
    
    def __init__(self, config_path: str):
        """
        Initialize pipeline with configuration.
        
        Args:
            config_path: Path to features.yaml
        """
        print("\n" + "="*60)
        print("Clinical MLOps - Feature Engineering Pipeline")
        print("="*60)
        
        # Load configuration
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        print(f"[OK] Loaded configuration: {config_path}")
        print(f"  Feature version: {self.config['feature_version']}")
        
        # Create Spark session
        self.spark = create_feature_engineering_spark()
        
        # Get S3 bucket
        self.s3_bucket = os.getenv("S3_BUCKET", "clinical-mlops")
        
        # Initialize feature generators
        self.temporal_gen = TemporalFeatureGenerator(self.config)
        self.lab_gen = LabFeatureGenerator(self.config)
        self.med_gen = MedicationFeatureGenerator(self.config)
        self.context_gen = PatientContextGenerator(self.config)
        self.derived_gen = DerivedFeatureGenerator(self.config)
        
        # Initialize feature store
        self.feature_store = FeatureStore(self.config, self.spark)
        
        # Initialize metadata tracker
        self.metadata = FeatureMetadata()
        self.metadata.set_version(self.config['feature_version'])
        
        print("="*60 + "\n")
    
    def _existing_paths(self, dataset: str, partition_key: str, dates) -> list:
        """Return the Silver partition paths that exist for the given dates."""
        base_path = f"s3a://{self.s3_bucket}/processed"
        paths = [f"{base_path}/{dataset}/{partition_key}={d}/" for d in dates]
        return [p for p in paths if path_exists(self.spark, p)]

    @staticmethod
    def _date_range(date: str, days_before: int = 0, days_after: int = 0) -> list:
        """List YYYY-MM-DD strings from days_before days earlier to days_after days later."""
        day = datetime.strptime(date, "%Y-%m-%d")
        return [(day + timedelta(days=offset)).strftime("%Y-%m-%d")
                for offset in range(-days_before, days_after + 1)]

    def check_silver_data_exists(self, date: str) -> bool:
        """
        Check if silver vitals exist for the given date.
        Read and access errors propagate; only a missing partition returns False.

        Args:
            date: Date string (YYYY-MM-DD)

        Returns:
            True if data exists, False otherwise
        """
        paths = self._existing_paths("patient_vitals_stream", "processing_date", [date])
        return bool(paths) and self.spark.read.parquet(*paths).limit(1).count() > 0

    def load_silver_data(self, date: str):
        """
        Load cleaned data from Silver layer.

        Vitals are the prediction rows for `date`. Labs and medications also load the
        configured number of earlier days so recency can look back across midnight.
        Adverse events load the days the label window reaches into. A missing optional
        partition is skipped; a read error fails the run.

        Args:
            date: Date string (YYYY-MM-DD)

        Returns:
            Tuple of DataFrames (vitals, adverse_events, labs, meds); adverse_events,
            labs and meds are None when no partition exists
        """
        print(f"\n{'='*60}")
        print(f"Loading Silver Layer Data: {date}")
        print(f"{'='*60}")

        point_in_time = self.config.get('point_in_time', {})
        window_hours = int(self.config['label']['prediction_window_hours'])
        lookahead_days = -(-window_hours // 24)

        # Load patient vitals (REQUIRED)
        vitals_paths = self._existing_paths("patient_vitals_stream", "processing_date", [date])
        if not vitals_paths:
            raise ValueError(f"No vitals data found for date {date}")
        vitals_df = self.spark.read.parquet(*vitals_paths)
        vitals_count = vitals_df.count()
        if vitals_count == 0:
            raise ValueError(f"No vitals data found for date {date}")
        print(f"  [OK] Loaded {vitals_count:,} vital records")

        # Load adverse events from the label window (needed to build labels)
        adverse_paths = self._existing_paths(
            "adverse_events_stream", "processing_date",
            self._date_range(date, days_after=lookahead_days)
        )
        adverse_df = self.spark.read.parquet(*adverse_paths) if adverse_paths else None
        print(f"  [OK] Adverse event partitions found: {len(adverse_paths)}")

        # Load lab results (OPTIONAL), including earlier days
        lab_paths = self._existing_paths(
            "lab_results", "date",
            self._date_range(date, days_before=int(point_in_time.get('lab_lookback_days', 7)))
        )
        labs_df = self.spark.read.parquet(*lab_paths) if lab_paths else None
        print(f"  [{'OK' if lab_paths else 'WARN'}] Lab partitions found: {len(lab_paths)}")

        # Load medications (OPTIONAL), including earlier days
        med_paths = self._existing_paths(
            "medications", "date",
            self._date_range(date, days_before=int(point_in_time.get('medication_lookback_days', 7)))
        )
        meds_df = self.spark.read.parquet(*med_paths) if med_paths else None
        print(f"  [{'OK' if med_paths else 'WARN'}] Medication partitions found: {len(med_paths)}")

        return vitals_df, adverse_df, labs_df, meds_df

    def generate_features(self, vitals_df, labs_df, meds_df):
        """
        Generate all features.
        
        Args:
            vitals_df: Vitals DataFrame
            labs_df: Labs DataFrame
            meds_df: Medications DataFrame
            
        Returns:
            DataFrame with all features
        """
        print(f"\n{'#'*60}")
        print("# FEATURE GENERATION")
        print(f"{'#'*60}")
        
        # Start with vitals (base dataset)
        features_df = vitals_df
        
        # 1. Temporal features
        features_df = self.temporal_gen.generate_features(features_df)
        
        # 2. Lab features
        if labs_df is not None:
            features_df = self.lab_gen.generate_features(features_df, labs_df)
        else:
            print("\n[WARN] Skipping lab features (no data)")
        
        # 3. Medication features
        if meds_df is not None:
            features_df = self.med_gen.generate_features(features_df, meds_df)
        else:
            print("\n[WARN] Skipping medication features (no data)")
        
        # 4. Patient context features
        features_df = self.context_gen.generate_features(features_df)
        
        # 5. Derived features
        features_df = self.derived_gen.generate_features(features_df)
        
        # Add processing metadata
        features_df = features_df \
            .withColumn("processed_at", current_timestamp()) \
            .withColumn("feature_version", lit(self.config['feature_version']))
        
        return features_df
    
    def create_labels(self, features_df, adverse_df, as_of: datetime):
        """
        Label each prediction row against adverse events in the following window.

        label = 1 when the patient has an event with t < event_time <= t + window,
        where t is the row timestamp, so the window crosses day boundaries. A row whose
        follow-up is still open (t + window > as_of) gets a null label and
        label_follow_up_complete = false; training must exclude those rows.
        See features/labeling.py for the same rules in plain pandas.

        Args:
            features_df: Features DataFrame
            adverse_df: Adverse events DataFrame, or None when no partition was found
            as_of: UTC time up to which events are considered fully loaded

        Returns:
            DataFrame with adverse_event_24h and label_follow_up_complete
        """
        print(f"\n{'='*60}")
        print("Creating Labels")
        print(f"{'='*60}")

        window_hours = int(self.config['label']['prediction_window_hours'])
        print(f"  Prediction window: {window_hours} hours after each row timestamp")
        print(f"  Follow-up considered complete up to: {as_of.isoformat()}")

        if adverse_df is None:
            if os.getenv("ALLOW_NO_ADVERSE_EVENTS", "false").lower() != "true":
                raise ValueError(
                    "No adverse-event partitions found for the label window; refusing to "
                    "label every row negative. Set ALLOW_NO_ADVERSE_EVENTS=true if this "
                    "period genuinely had no events."
                )
            print("  [WARN] ALLOW_NO_ADVERSE_EVENTS=true: no events, complete rows labelled 0")
            events = None
        else:
            events = adverse_df.select(
                col("patient_id").alias("_event_patient"),
                col("event_timestamp").alias("_event_ts"),
            ).where(col("_event_ts").isNotNull())

        window = expr(f"INTERVAL {window_hours} HOURS")
        follow_up_complete = (col("timestamp") + window) <= lit(as_of.replace(tzinfo=None))

        if events is not None:
            keyed = features_df.select("patient_id", "timestamp").distinct()
            hits = keyed.join(
                events,
                (col("patient_id") == col("_event_patient"))
                & (col("_event_ts") > col("timestamp"))
                & (col("_event_ts") <= col("timestamp") + window),
                "inner",
            ).select("patient_id", "timestamp").distinct().withColumn("_hit", lit(1))
            labeled_df = features_df.join(hits, ["patient_id", "timestamp"], "left")
        else:
            labeled_df = features_df.withColumn("_hit", lit(None).cast("int"))

        labeled_df = labeled_df \
            .withColumn("label_follow_up_complete", follow_up_complete) \
            .withColumn(
                "adverse_event_24h",
                when(col("label_follow_up_complete"), coalesce(col("_hit"), lit(0)))
            ) \
            .drop("_hit")

        stats = labeled_df.agg(
            expr("count(*) as total"),
            expr("sum(case when adverse_event_24h = 1 then 1 else 0 end) as positive"),
            expr("sum(case when adverse_event_24h = 0 then 1 else 0 end) as negative"),
            expr("sum(case when label_follow_up_complete then 0 else 1 end) as open_follow_up"),
        ).collect()[0]
        total = stats["total"] or 0
        positive = stats["positive"] or 0
        negative = stats["negative"] or 0
        open_follow_up = stats["open_follow_up"] or 0
        positive_rate = (positive / (positive + negative) * 100) if (positive + negative) else 0

        print(f"  [OK] Positive labels: {positive:,} ({positive_rate:.2f}% of labelled rows)")
        print(f"  [OK] Negative labels: {negative:,}")
        print(f"  [INFO] Open follow-up (label null): {open_follow_up:,} of {total:,} rows")

        return labeled_df

    def track_metadata(self, features_df):
        """
        Track feature metadata.
        
        Args:
            features_df: Features DataFrame
        """
        print(f"\n{'='*60}")
        print("Tracking Feature Metadata")
        print(f"{'='*60}")
        
        # Get all feature columns
        exclude_cols = ['patient_id', 'timestamp', 'processing_date', 
                       'processed_at', 'feature_version', 'adverse_event_24h',
                       'label_follow_up_complete',
                       'source', 'trial_site', 'trial_arm']
        
        feature_cols = [c for c in features_df.columns if c not in exclude_cols]
        
        # Register each feature
        for col_name in feature_cols:
            dtype = str(features_df.schema[col_name].dataType)
            
            # Determine source
            if col_name.startswith('heart_rate') or col_name.startswith('bp_') or \
               col_name.startswith('temperature') or col_name.startswith('spo2'):
                source = "patient_vitals_stream"
            elif col_name.startswith('lab_'):
                source = "lab_results"
            elif col_name.startswith('current_medication') or col_name.startswith('high_risk') or \
                 col_name.startswith('drug_') or col_name.startswith('days_on'):
                source = "medications"
            elif col_name.startswith('days_since') or col_name.startswith('trial_'):
                source = "patient_context"
            else:
                source = "derived"
            
            self.metadata.add_feature(
                name=col_name,
                dtype=dtype,
                description=f"Feature: {col_name}",
                source=source,
                computation="Generated by feature engineering pipeline"
            )
        
        # Print summary
        summary = self.metadata.summary()
        print(f"\n  Total features: {summary['total_features']}")
        print(f"  By source:")
        for source, count in summary['by_source'].items():
            print(f"    - {source}: {count}")
        
        # Save metadata
        metadata_path = "/app/data/feature_metadata.json"
        os.makedirs(os.path.dirname(metadata_path), exist_ok=True)
        self.metadata.save(metadata_path)
    
    @staticmethod
    def label_as_of() -> datetime:
        """UTC time up to which events count as loaded: LABEL_AS_OF (ISO 8601) or now."""
        configured = os.getenv("LABEL_AS_OF")
        if not configured:
            return datetime.now(timezone.utc)
        parsed = datetime.fromisoformat(configured)
        if parsed.tzinfo:
            return parsed.astimezone(timezone.utc)
        return parsed.replace(tzinfo=timezone.utc)

    def run(self, date: str):
        """
        Run full feature engineering pipeline for a given date.
        
        Args:
            date: Date string (YYYY-MM-DD)
        """
        start_time = datetime.utcnow()
        
        print(f"\n{'#'*60}")
        print(f"# Running Pipeline for: {date}")
        print(f"{'#'*60}\n")
        
        # Check if data exists
        print("Checking if silver data exists...")
        if not self.check_silver_data_exists(date):
            print(f"\n[FAIL] No silver data found for {date}")
            print("\nPossible solutions:")
            print("1. Run Spark streaming processor first:")
            print("   docker-compose logs spark-streaming")
            print("2. Run batch processor:")
            print("   docker-compose run --rm spark-batch")
            print("3. Wait for data to be processed (streaming runs continuously)")
            print("4. Check MinIO for data:")
            print("   http://localhost:9001")
            sys.exit(1)
        
        print(f"[OK] Silver data exists for {date}\n")
        
        try:
            # 1. Load silver data
            vitals_df, adverse_df, labs_df, meds_df = self.load_silver_data(date)
            
            # 2. Generate features
            features_df = self.generate_features(vitals_df, labs_df, meds_df)
            
            # 3. Create labels
            labeled_df = self.create_labels(features_df, adverse_df, self.label_as_of())
            
            # 4. Write to offline store
            self.feature_store.write_offline(labeled_df, date)
            
            # 5. Update online store
            self.feature_store.update_online(labeled_df)
            
            # 6. Track metadata
            self.track_metadata(labeled_df)
            
            # Print summary
            duration = (datetime.utcnow() - start_time).total_seconds()
            
            print(f"\n{'='*60}")
            print("PIPELINE COMPLETE")
            print(f"{'='*60}")
            print(f"Date: {date}")
            print(f"Duration: {duration:.2f} seconds")
            print(f"[OK] Feature pipeline completed")
            print(f"Metadata: /app/data/feature_metadata.json")
            print(f"{'='*60}\n")
            
        except Exception as e:
            duration = (datetime.utcnow() - start_time).total_seconds()
            print(f"\n{'='*60}")
            print("PIPELINE FAILED")
            print(f"{'='*60}")
            print(f"Error: {type(e).__name__}: {e}")
            print(f"Duration: {duration:.2f} seconds")
            print(f"{'='*60}\n")
            import traceback
            traceback.print_exc()
            raise
        
        finally:
            self.spark.stop()


def main():
    """Main entry point."""
    # Get date from environment or use today
    date_str = os.getenv("PROCESS_DATE")
    
    if not date_str:
        # Use today
        today = datetime.now(timezone.utc)
        date_str = today.strftime("%Y-%m-%d")
    datetime.strptime(date_str, "%Y-%m-%d")  # fail early on a malformed PROCESS_DATE
    
    print(f"\nProcessing date: {date_str}\n")
    
    # Run pipeline
    pipeline = FeatureEngineeringPipeline("/app/config/features.yaml")
    pipeline.run(date_str)


if __name__ == "__main__":
    main()