"""
Medication feature generation.

Every feature is point in time: a vitals row at timestamp t only sees medication
records with time <= t, and recency is measured from t, not from the run date.
The same rules are stated in plain pandas in point_in_time.py.
"""

from typing import Dict, List

from pyspark.sql import DataFrame
from pyspark.sql.functions import (
    col, count, expr, lit, max as spark_max, sum as spark_sum, unix_timestamp, upper, when
)

KEY = ["patient_id", "timestamp"]
SECONDS_PER_DAY = 86400.0
CURRENT_MEDICATION_WINDOW_HOURS = 24


class MedicationFeatureGenerator:
    """
    Generate features from medication data.
    """

    def __init__(self, config: Dict):
        """
        Initialize with feature configuration.

        Args:
            config: Feature configuration dictionary
        """
        self.config = config
        self.med_config = config['feature_groups']['medications']
        self.high_risk_drugs = self.med_config['high_risk_drugs']

        print(f"[OK] Initialized MedicationFeatureGenerator")
        print(f"  High-risk drugs: {len(self.high_risk_drugs)}")

    def generate_features(self, vitals_df: DataFrame, meds_df: DataFrame) -> DataFrame:
        """
        Generate point-in-time medication features.

        Args:
            vitals_df: Patient vitals DataFrame (defines the prediction timestamps)
            meds_df: Medications DataFrame (include earlier days for recency)

        Returns:
            DataFrame with medication features
        """
        print(f"\n{'='*60}")
        print("Generating Medication Features")
        print(f"{'='*60}")

        keys = vitals_df.select(*KEY).distinct()
        meds = meds_df.select(
            col("patient_id").alias("_med_patient"),
            upper(col("drug_name")).alias("_med_drug"),
            col("timestamp").alias("_med_ts"),
        ).where(col("_med_ts").isNotNull())

        # Each (patient, vitals timestamp) pairs only with records at or before it.
        history = keys.join(
            meds,
            (col("patient_id") == col("_med_patient")) & (col("_med_ts") <= col("timestamp")),
            "inner",
        )

        # Silver upper-cases drug names, so compare against upper-cased config names.
        high_risk = [drug.upper() for drug in self.high_risk_drugs]
        is_high_risk = col("_med_drug").isin(high_risk).cast("int")

        recent = history.where(
            col("_med_ts") > col("timestamp") - expr(f"INTERVAL {CURRENT_MEDICATION_WINDOW_HOURS} HOURS")
        )
        current = recent.groupBy(*KEY).agg(
            count("_med_drug").alias("current_medication_count"),
            spark_sum(is_high_risk).alias("_high_risk_count"),
        ) \
            .withColumn("high_risk_drug_flag", when(col("_high_risk_count") >= 1, 1).otherwise(0)) \
            .withColumn("drug_interaction_flag", when(col("_high_risk_count") >= 2, 1).otherwise(0)) \
            .drop("_high_risk_count")

        # Days since the most recent medication record visible at t (null when none).
        last_med = history.groupBy(*KEY).agg(spark_max("_med_ts").alias("_last_med_ts")) \
            .select(
                *KEY,
                ((unix_timestamp(col("timestamp")) - unix_timestamp(col("_last_med_ts")))
                 / lit(SECONDS_PER_DAY)).alias("days_on_current_med"),
            )

        result_df = vitals_df \
            .join(current, KEY, "left") \
            .join(last_med, KEY, "left") \
            .fillna({
                "current_medication_count": 0,
                "high_risk_drug_flag": 0,
                "drug_interaction_flag": 0,
            })

        print(f"\n  [OK] Generated {len(self.get_feature_names())} medication features")
        return result_df

    def get_feature_names(self) -> List[str]:
        """Get list of all medication feature names."""
        return [
            "current_medication_count",
            "high_risk_drug_flag",
            "drug_interaction_flag",
            "days_on_current_med"
        ]
