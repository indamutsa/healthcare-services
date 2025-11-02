"""
Feast Feature Store Integration
Replaces custom feature_store.py with Feast framework
"""

import os
import yaml
from datetime import datetime, timedelta
from typing import Dict, List
from pyspark.sql import DataFrame, SparkSession

# Feast imports
from feast import FeatureStore


class FeastFeatureStore:
    """
    Feast-based feature store implementation.
    Maintains same interface as original FeatureStore class.
    """
    
    def __init__(self, config: Dict, spark: SparkSession):
        """
        Initialize Feast feature store.
        
        Args:
            config: Feature store configuration
            spark: SparkSession for offline storage
        """
        self.config = config
        self.spark = spark
        
        # Initialize Feast feature store
        self.fs = FeatureStore(repo_path=".")
        
        # Store configuration for compatibility
        self.offline_path = "data/features/offline/"  # Default path
        self.online_config = {
            'host': 'localhost',
            'port': 6379,
            'ttl_hours': 24
        }
        
        print(f"✓ Initialized Feast FeatureStore")
        print(f"  Registry: {self.fs.config.registry}")
        print(f"  Online Store: Redis")
    
    def write_offline(self, df: DataFrame, date: str):
        """
        Write features to offline store using Feast materialization.
        
        Args:
            df: Features DataFrame
            date: Partition date (YYYY-MM-DD)
        """
        print(f"\n{'='*60}")
        print("Writing to Offline Feature Store (Feast)")
        print(f"{'='*60}")
        
        # Convert date to datetime for Feast
        start_date = datetime.strptime(date, "%Y-%m-%d")
        end_date = start_date + timedelta(days=1)
        
        try:
            # Materialize features for the date range
            self.fs.materialize(
                start_date=start_date,
                end_date=end_date
            )
            
            record_count = df.count()
            print(f"  ✓ Materialized {record_count:,} records for date: {date}")
            
        except Exception as e:
            print(f"  ✗ Error materializing features: {e}")
            # Fallback: write directly to S3 for compatibility
            self._write_direct_to_s3(df, date)
    
    def update_online(self, df: DataFrame):
        """
        Update online store with latest features using Feast push.
        
        Args:
            df: Features DataFrame with patient_id column
        """
        print(f"\n{'='*60}")
        print("Updating Online Feature Store (Feast)")
        print(f"{'='*60}")
        
        # Convert DataFrame to format suitable for Feast push
        try:
            # Get feature columns (exclude metadata)
            exclude_cols = ['patient_id', 'timestamp', 'processing_date', 'processed_at', 
                          'feature_version', 'adverse_event_24h']
            feature_cols = [c for c in df.columns if c not in exclude_cols]
            
            print(f"  Feature columns: {len(feature_cols)}")
            
            # Convert to pandas for Feast push (for small batches)
            # In production, use Spark-based push or batch materialization
            pandas_df = df.select("patient_id", "timestamp", *feature_cols).toPandas()
            
            # Push features to online store
            self.fs.push(
                feature_service="real_time_features",
                df=pandas_df,
                allow_registry_cache=False
            )
            
            print(f"  ✓ Pushed {len(pandas_df):,} records to online store")
            
        except Exception as e:
            print(f"  ✗ Error pushing to online store: {e}")
            # Fallback: use direct Redis update for compatibility
            self._update_direct_redis(df)
    
    def read_offline(self, date_range: List[str]) -> DataFrame:
        """
        Read features from offline store using Feast.
        
        Args:
            date_range: List of dates (YYYY-MM-DD)
            
        Returns:
            DataFrame with features
        """
        print(f"\n{'='*60}")
        print("Reading from Offline Feature Store (Feast)")
        print(f"{'='*60}")
        
        # Convert date range to datetime
        start_date = datetime.strptime(date_range[0], "%Y-%m-%d")
        end_date = datetime.strptime(date_range[-1], "%Y-%m-%d") + timedelta(days=1)
        
        try:
            # Get historical features
            entity_df = self._create_entity_dataframe(date_range)
            
            # Retrieve features using Feast
            training_df = self.fs.get_historical_features(
                entity_df=entity_df,
                features=self.fs.get_feature_service("ml_training_features")
            ).to_df()
            
            # Convert back to Spark DataFrame
            spark_df = self.spark.createDataFrame(training_df)
            
            record_count = spark_df.count()
            print(f"  ✓ Read {record_count:,} records")
            
            return spark_df
            
        except Exception as e:
            print(f"  ✗ Error reading from offline store: {e}")
            # Fallback: read directly from S3
            return self._read_direct_from_s3(date_range)
    
    def get_online_features(self, patient_id: str) -> Dict:
        """
        Retrieve features for a patient from online store.
        
        Args:
            patient_id: Patient identifier
            
        Returns:
            Dictionary of features
        """
        try:
            # Get online features using Feast
            feature_vector = self.fs.get_online_features(
                features=self.fs.get_feature_service("real_time_features"),
                entity_rows=[{"patient_id": patient_id}]
            ).to_dict()
            
            return feature_vector
            
        except Exception as e:
            print(f"✗ Error retrieving features for {patient_id}: {e}")
            return {}
    
    def get_online_stats(self) -> Dict:
        """
        Get statistics about online feature store.
        
        Returns:
            Dictionary with stats
        """
        # This would require custom implementation with Redis client
        # For now, return basic stats
        return {
            "total_patients": "N/A (Feast managed)",
            "store_type": "Feast with Redis",
            "feature_services": ["ml_training_features", "real_time_features"]
        }
    
    def _write_direct_to_s3(self, df: DataFrame, date: str):
        """Fallback: write directly to S3 for compatibility."""
        output_path = f"{self.offline_path}date={date}/"
        
        try:
            df.write \
                .mode("overwrite") \
                .format("parquet") \
                .option("compression", "snappy") \
                .save(output_path)
            
            record_count = df.count()
            print(f"  ✓ Fallback: Wrote {record_count:,} records to: {output_path}")
            
        except Exception as e:
            print(f"  ✗ Fallback write failed: {e}")
    
    def _update_direct_redis(self, df: DataFrame):
        """Fallback: update Redis directly for compatibility."""
        import redis
        
        redis_client = redis.Redis(
            host=self.online_config['host'],
            port=self.online_config['port'],
            decode_responses=True
        )
        
        try:
            # Convert to list of dictionaries
            rows = df.select("patient_id", *[c for c in df.columns if c != "patient_id"]).collect()
            
            updated_count = 0
            for row in rows:
                patient_id = row['patient_id']
                redis_key = f"patient:{patient_id}:features"
                
                # Build feature mapping
                features = {}
                for col_name in row.asDict().keys():
                    if col_name != 'patient_id':
                        features[col_name] = str(row[col_name])
                
                redis_client.hset(redis_key, mapping=features)
                redis_client.expire(redis_key, self.online_config['ttl_hours'] * 3600)
                updated_count += 1
            
            print(f"  ✓ Fallback: Updated {updated_count:,} patients in Redis")
            
        except Exception as e:
            print(f"  ✗ Fallback Redis update failed: {e}")
    
    def _read_direct_from_s3(self, date_range: List[str]) -> DataFrame:
        """Fallback: read directly from S3."""
        paths = [f"{self.offline_path}date={date}/" for date in date_range]
        
        try:
            df = self.spark.read.parquet(*paths)
            return df
        except Exception as e:
            print(f"  ✗ Fallback read failed: {e}")
            return self.spark.createDataFrame([], self.spark.sparkContext.emptyRDD())
    
    def _create_entity_dataframe(self, date_range: List[str]):
        """Create entity DataFrame for Feast historical feature retrieval."""
        import pandas as pd
        
        # Get unique patient IDs from the date range
        paths = [f"{self.offline_path}date={date}/" for date in date_range]
        
        try:
            # Read a sample to get patient IDs
            sample_df = self.spark.read.parquet(paths[0]).limit(1000)
            patient_ids = [row['patient_id'] for row in sample_df.select('patient_id').collect()]
            
            # Create entity DataFrame
            entity_data = []
            for patient_id in patient_ids:
                for date in date_range:
                    entity_data.append({
                        'patient_id': patient_id,
                        'event_timestamp': datetime.strptime(date, "%Y-%m-%d")
                    })
            
            return pd.DataFrame(entity_data)
            
        except Exception:
            # Return empty DataFrame if no data
            return pd.DataFrame(columns=['patient_id', 'event_timestamp'])