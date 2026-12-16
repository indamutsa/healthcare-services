"""
Load and prepare data from feature store.
"""

import pandas as pd
import numpy as np
from typing import Tuple, List, Dict
from pyspark.sql import SparkSession

from utils.dataset_checks import (
    class_counts,
    drop_open_follow_up,
    parse_date_range,
    temporal_split_positions,
    validate_splits,
    validate_target,
)


class FeatureStoreLoader:
    """Load features from offline feature store."""
    
    def __init__(self, config: dict):
        """
        Initialize loader.

        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.spark = self._init_spark()
        self.data_quality_warnings = {}
        
    def _init_spark(self) -> SparkSession:
        """Initialize Spark session with S3 configuration."""
        print("Initializing Spark session...")
        
        s3 = self.config['s3']
        if bool(s3.get('access_key')) != bool(s3.get('secret_key')):
            raise ValueError("S3_ACCESS_KEY and S3_SECRET_KEY must be set together")

        builder = (
            SparkSession.builder
            .appName("FeatureLoader")
            .config("spark.jars.packages", "org.apache.hadoop:hadoop-aws:3.3.4")
            .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
            .config("spark.sql.session.timeZone", "UTC")
        )
        if s3.get('endpoint'):
            builder = (
                builder
                .config("spark.hadoop.fs.s3a.endpoint", s3['endpoint'])
                .config("spark.hadoop.fs.s3a.path.style.access", "true")
                .config("spark.hadoop.fs.s3a.connection.ssl.enabled",
                        str(not s3['endpoint'].startswith("http://")).lower())
            )
        if s3.get('access_key'):
            builder = (
                builder
                .config("spark.hadoop.fs.s3a.access.key", s3['access_key'])
                .config("spark.hadoop.fs.s3a.secret.key", s3['secret_key'])
            )
        spark = builder.getOrCreate()

        spark.sparkContext.setLogLevel("WARN")
        
        print("[OK] Spark session initialized")
        return spark
    
    def load_data(self) -> pd.DataFrame:
        """
        Load features from the offline store for an explicit date range.

        Fails, with row counts, when the range is missing, the store has no date
        partition, or no rows fall inside the range.

        Returns:
            DataFrame with features and target
        """
        print(f"\n{'='*60}")
        print("Loading Data from Feature Store")
        print(f"{'='*60}")

        first, last = parse_date_range(
            self.config['data'].get('start_date'), self.config['data'].get('end_date')
        )
        path = self.config['data']['offline_store_path']
        if not path.startswith("s3a://") or path.startswith("s3a:///"):
            raise ValueError(f"Offline store path has no bucket: {path!r} (is S3_BUCKET set?)")

        print(f"Path: {path}")
        print(f"Date range: {first} to {last}")

        df_spark = self.spark.read.parquet(path)
        if 'date' not in df_spark.columns:
            raise ValueError("Offline store has no 'date' partition column; cannot apply the date range")

        total_rows = df_spark.count()
        df_spark = df_spark.filter(
            (df_spark.date.cast("string") >= first.isoformat())
            & (df_spark.date.cast("string") <= last.isoformat())
        )
        df = df_spark.toPandas()
        if len(df) == 0:
            raise ValueError(
                f"No rows between {first} and {last} (offline store holds {total_rows:,} rows in total)"
            )

        print(f"[OK] Loaded {len(df):,} records")

        # Rows still inside their follow-up window have a null label and are not trainable
        target_col = self.config['data']['target_column']
        if target_col not in df.columns:
            raise ValueError(f"Target column '{target_col}' not found in data")
        loaded_rows = len(df)
        df = drop_open_follow_up(df, target_col)
        if len(df) == 0:
            raise ValueError(f"All {loaded_rows:,} rows have incomplete label follow-up")

        print(f"[OK] Columns: {len(df.columns)}")
        print(f"[OK] Memory: {df.memory_usage(deep=True).sum() / 1024**2:.2f} MB")

        # Basic data quality checks
        self._validate_data(df)

        return df

    def _validate_data(self, df: pd.DataFrame):
        """Validate loaded data and collect quality warnings."""
        target_col = self.config['data']['target_column']

        # Check target column exists
        if target_col not in df.columns:
            raise ValueError(f"Target column '{target_col}' not found in data")

        validate_target(df[target_col].astype(int), "Labelled dataset")

        # Check for missing values
        missing_pct = df.isnull().sum() / len(df) * 100
        high_missing_cols = missing_pct[missing_pct > 50]

        if len(high_missing_cols) > 0:
            print(f"[WARN] {len(high_missing_cols)} columns have >50% missing values")
            self.data_quality_warnings['high_missing_values'] = {
                'n_columns': len(high_missing_cols),
                'max_missing_pct': float(missing_pct.max()),
                'columns': high_missing_cols.index.tolist()[:10]  # Top 10
            }

        # Check for columns with all same values
        constant_cols = [col for col in df.columns if df[col].nunique() <= 1]
        if len(constant_cols) > 0:
            print(f"[WARN] {len(constant_cols)} columns have constant values")
            self.data_quality_warnings['constant_columns'] = {
                'n_columns': len(constant_cols),
                'columns': constant_cols[:10]  # Top 10
            }

        # Check target distribution
        target_dist = df[target_col].value_counts(normalize=True)
        print(f"\nTarget distribution:")
        for val, pct in target_dist.items():
            print(f"  {val}: {pct:.2%}")

        imbalance_ratio = target_dist.min() / target_dist.max()
        if imbalance_ratio < 0.01:
            print(f"[WARN] Severe class imbalance detected (ratio: {imbalance_ratio:.4f})")
            self.data_quality_warnings['class_imbalance'] = {
                'imbalance_ratio': float(imbalance_ratio),
                'minority_class_pct': float(target_dist.min())
            }

        # Check for duplicate rows
        n_duplicates = df.duplicated().sum()
        if n_duplicates > 0:
            dup_pct = n_duplicates / len(df) * 100
            print(f"[WARN] {n_duplicates} duplicate rows ({dup_pct:.2f}%)")
            self.data_quality_warnings['duplicate_rows'] = {
                'n_duplicates': int(n_duplicates),
                'duplicate_pct': float(dup_pct)
            }

    def get_data_quality_warnings(self) -> Dict:
        """Return collected data quality warnings."""
        return self.data_quality_warnings
    
    def prepare_features(
        self, 
        df: pd.DataFrame
    ) -> Tuple[pd.DataFrame, pd.Series, pd.Series, List[str]]:
        """
        Prepare features and target.

        Only numeric columns become features, as float64. Rows need a timestamp:
        a temporal split without one would not be temporal.
        
        Args:
            df: Raw DataFrame
            
        Returns:
            Tuple of (X, y, timestamps, feature_names)
        """
        print(f"\n{'='*60}")
        print("Preparing Features")
        print(f"{'='*60}")
        
        # Get target column
        target_col = self.config['data']['target_column']
        y = df[target_col].astype(int)
        
        if 'timestamp' not in df.columns:
            raise ValueError("Offline features have no 'timestamp' column; cannot split by time")
        timestamps = pd.to_datetime(df['timestamp'])
        
        # Get feature columns
        default_excludes = {
            "patient_id",
            "timestamp",
            "updated_at",
            "adverse_event_24h",
            "label_follow_up_complete",
            "date",
            "processing_date",
            "processed_at",
            "feature_version",
            "source",
            "trial_site",
            "trial_arm",
            "kafka_timestamp"
        }
        exclude_cols = default_excludes.union(set(self.config['data'].get('exclude_columns', [])))
        candidate_cols = [col for col in df.columns if col not in exclude_cols]
        feature_cols = [
            col for col in candidate_cols
            if pd.api.types.is_numeric_dtype(df[col]) or pd.api.types.is_bool_dtype(df[col])
        ]
        skipped = sorted(set(candidate_cols) - set(feature_cols))
        if skipped:
            print(f"[WARN] Skipping non-numeric columns: {skipped}")
        if not feature_cols:
            raise ValueError("No numeric feature columns found")
        
        # Extract features
        X = df[feature_cols].astype("float64")
        
        # Handle infinite values
        X = X.replace([np.inf, -np.inf], np.nan)
        
        print(f"[OK] Features: {X.shape[1]} columns")
        print(f"[OK] Samples: {len(X):,} rows")
        print(f"[OK] Target: {y.name}")
        print(f"  Class counts: {class_counts(y)}")
        
        return X, y, timestamps, feature_cols
    
    def temporal_split(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        timestamps: pd.Series
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame,
               pd.Series, pd.Series, pd.Series]:
        """
        Split data temporally to prevent data leakage.
        
        Args:
            X: Features
            y: Target
            timestamps: Timestamps
            
        Returns:
            X_train, X_val, X_test, y_train, y_val, y_test
        """
        print(f"\n{'='*60}")
        print("Temporal Data Split")
        print(f"{'='*60}")
        
        split_config = self.config['data']['split_ratios']
        embargo_hours = float(self.config['data'].get('embargo_hours', 0))
        train_idx, val_idx, test_idx = temporal_split_positions(
            timestamps, split_config['train'], split_config['val'], embargo_hours
        )
        n = len(timestamps)
        
        # Split data
        X_train, y_train = X.loc[train_idx], y.loc[train_idx]
        X_val, y_val = X.loc[val_idx], y.loc[val_idx]
        X_test, y_test = X.loc[test_idx], y.loc[test_idx]

        # Fail with row and class counts before anything is trained
        print(f"Embargo before each later split: {embargo_hours:g} hours")
        for name, split_y in (("Train", y_train), ("Validation", y_val), ("Test", y_test)):
            print(f"{name}: {len(split_y):,} rows, class counts {class_counts(split_y)}")
        validate_splits(y_train, y_val, y_test)
        
        # Print split summary
        print(f"Train: {len(X_train):,} samples ({len(X_train)/n:.1%})")
        print(f"  Positive rate: {y_train.mean():.3f}")
        print(f"  Date range: {timestamps.loc[train_idx].min()} to {timestamps.loc[train_idx].max()}")
        
        print(f"\nValidation: {len(X_val):,} samples ({len(X_val)/n:.1%})")
        print(f"  Positive rate: {y_val.mean():.3f}")
        print(f"  Date range: {timestamps.loc[val_idx].min()} to {timestamps.loc[val_idx].max()}")
        
        print(f"\nTest: {len(X_test):,} samples ({len(X_test)/n:.1%})")
        print(f"  Positive rate: {y_test.mean():.3f}")
        print(f"  Date range: {timestamps.loc[test_idx].min()} to {timestamps.loc[test_idx].max()}")
        
        return X_train, X_val, X_test, y_train, y_val, y_test
    
    def close(self):
        """Close Spark session."""
        if self.spark:
            self.spark.stop()
            print("[OK] Spark session closed")
