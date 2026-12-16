"""
Lab result feature generation.

Every feature is point in time: a vitals row at timestamp t only sees lab results
with result time <= t, and recency is measured from t, not from the run date.
The same rules are stated in plain pandas in point_in_time.py.
"""

from functools import reduce
from operator import or_
from typing import Dict, List

from pyspark.sql import DataFrame
from pyspark.sql.functions import (
    col, count, expr, lit, max as spark_max, max_by, min_by, unix_timestamp, upper
)

KEY = ["patient_id", "timestamp"]
SECONDS_PER_DAY = 86400.0

# Reference ranges for synthetic lab records (test names are upper-cased in Silver).
ABNORMAL_RANGES = {
    "ALT": (7, 56),
    "AST": (10, 40),
    "CREATININE": (0.6, 1.2),
}
ABNORMAL_WINDOW_DAYS = 7


class LabFeatureGenerator:
    """
    Generate features from lab test results.
    """

    def __init__(self, config: Dict):
        """
        Initialize with feature configuration.

        Args:
            config: Feature configuration dictionary
        """
        self.config = config
        self.lab_config = config['feature_groups']['lab_results']
        self.tests = self.lab_config['tests']

        print(f"[OK] Initialized LabFeatureGenerator")
        print(f"  Tracking {len(self.tests)} lab tests")

    def generate_features(self, vitals_df: DataFrame, labs_df: DataFrame) -> DataFrame:
        """
        Generate point-in-time lab features.

        Args:
            vitals_df: Patient vitals DataFrame (defines the prediction timestamps)
            labs_df: Lab results DataFrame (include earlier days for recency)

        Returns:
            DataFrame with lab features
        """
        print(f"\n{'='*60}")
        print("Generating Lab Features")
        print(f"{'='*60}")

        keys = vitals_df.select(*KEY).distinct()
        labs = labs_df.select(
            col("patient_id").alias("_lab_patient"),
            upper(col("test_name")).alias("_lab_test"),
            col("value").cast("double").alias("_lab_value"),
            col("timestamp").alias("_lab_ts"),
        ).where(col("_lab_ts").isNotNull() & col("_lab_value").isNotNull())

        # Each (patient, vitals timestamp) pairs only with labs resulted at or before it.
        history = keys.join(
            labs,
            (col("patient_id") == col("_lab_patient")) & (col("_lab_ts") <= col("timestamp")),
            "inner",
        )

        per_test = history.groupBy(*KEY, "_lab_test").agg(
            max_by("_lab_value", "_lab_ts").alias("_latest"),
            min_by("_lab_value", "_lab_ts").alias("_baseline"),
            spark_max("_lab_ts").alias("_last_ts"),
        )

        result_df = vitals_df
        feature_count = 0

        for test in self.tests:
            print(f"\n  Processing test: {test}")
            test_features = per_test.where(col("_lab_test") == test.upper()).select(
                *KEY,
                col("_latest").alias(f"lab_{test}_latest"),
                (col("_latest") - col("_baseline")).alias(f"lab_{test}_change_from_baseline"),
                ((unix_timestamp(col("timestamp")) - unix_timestamp(col("_last_ts")))
                 / lit(SECONDS_PER_DAY)).alias(f"lab_{test}_days_since_last"),
            )
            result_df = result_df.join(test_features, KEY, "left")
            feature_count += 3

        abnormal = reduce(or_, [
            (col("_lab_test") == name) & ((col("_lab_value") < low) | (col("_lab_value") > high))
            for name, (low, high) in ABNORMAL_RANGES.items()
        ])
        abnormal_counts = history \
            .where(col("_lab_ts") > col("timestamp") - expr(f"INTERVAL {ABNORMAL_WINDOW_DAYS} DAYS")) \
            .where(abnormal) \
            .groupBy(*KEY) \
            .agg(count(lit(1)).alias("lab_abnormal_count_7d"))

        result_df = result_df.join(abnormal_counts, KEY, "left") \
            .fillna({"lab_abnormal_count_7d": 0})
        feature_count += 1

        print(f"\n  [OK] Generated {feature_count} lab features")
        return result_df

    def get_feature_names(self) -> List[str]:
        """Get list of all lab feature names."""
        features = []

        for test in self.tests:
            features.extend([
                f"lab_{test}_latest",
                f"lab_{test}_change_from_baseline",
                f"lab_{test}_days_since_last"
            ])

        features.append("lab_abnormal_count_7d")

        return features
