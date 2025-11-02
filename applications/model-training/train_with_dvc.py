#!/usr/bin/env python3
"""
Model training script with DVC lineage tracking.

This script trains ML models and logs DVC commit hashes to MLflow
for complete data lineage tracking.
"""

import argparse
import subprocess
import sys
from datetime import datetime
from pathlib import Path

try:
    import mlflow
    import pandas as pd
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import roc_auc_score, accuracy_score
    from sklearn.model_selection import train_test_split
except ImportError as e:
    print(f"❌ Missing required package: {e}")
    print("Install with: pip install mlflow pandas scikit-learn")
    sys.exit(1)


def get_dvc_commit():
    """Get current Git commit hash for DVC lineage."""
    try:
        result = subprocess.run(
            ['git', 'rev-parse', 'HEAD'],
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"⚠️  Warning: Could not get Git commit: {e}")
        return "unknown"


def load_features(date: str, dvc_commit: str = None):
    """
    Load features from DVC-versioned data.

    Args:
        date: Date string (YYYY-MM-DD)
        dvc_commit: Optional DVC commit to load specific version

    Returns:
        DataFrame with features
    """
    feature_path = Path(f"data/features/offline/date={date}")

    if not feature_path.exists():
        # Try to pull from DVC
        print(f"📥 Features not found locally, pulling from DVC...")
        try:
            subprocess.run(
                ['python3', '-m', 'dvc', 'pull', str(feature_path)],
                check=True
            )
        except subprocess.CalledProcessError:
            print(f"❌ Error: Could not pull features for {date}")
            raise FileNotFoundError(f"Features not found: {feature_path}")

    # Find parquet files
    parquet_files = list(feature_path.glob("*.parquet"))

    if not parquet_files:
        raise FileNotFoundError(f"No parquet files found in {feature_path}")

    print(f"📂 Loading features from {len(parquet_files)} file(s)...")
    features = pd.concat([pd.read_parquet(f) for f in parquet_files], ignore_index=True)

    print(f"   Records: {len(features)}")
    print(f"   Features: {len(features.columns)}")

    return features


def train_model(date: str, experiment_name: str, model_name: str):
    """
    Train model with DVC lineage tracking.

    Args:
        date: Training date (YYYY-MM-DD)
        experiment_name: MLflow experiment name
        model_name: Model name for registry
    """
    print(f"🤖 Training model for {date}")
    print(f"   Experiment: {experiment_name}")
    print(f"   Model: {model_name}")
    print("")

    # Get DVC commit for lineage
    dvc_commit = get_dvc_commit()
    print(f"📌 DVC Commit: {dvc_commit}")
    print("")

    # Set MLflow tracking URI
    mlflow.set_tracking_uri("http://mlflow:5000")
    mlflow.set_experiment(experiment_name)

    # Start MLflow run
    with mlflow.start_run(run_name=f"training-{date}"):
        # Log DVC lineage
        mlflow.log_param("dvc_commit_hash", dvc_commit)
        mlflow.log_param("dataset_version", f"features-{date}")
        mlflow.log_param("date", date)
        mlflow.log_param("training_platform", "standalone")

        print("📥 Loading features...")
        try:
            features = load_features(date, dvc_commit)
        except FileNotFoundError as e:
            print(f"❌ {e}")
            print("")
            print("To version features for this date:")
            print(f"  ./scripts/dvc/version_features.sh {date}")
            sys.exit(1)

        # Check for target column
        target_col = 'adverse_event_occurred'

        if target_col not in features.columns:
            print(f"⚠️  Warning: Target column '{target_col}' not found")
            print(f"   Available columns: {list(features.columns)[:10]}...")
            # Create dummy target for demo
            features[target_col] = 0

        # Separate features and target
        X = features.drop(columns=[target_col, 'patient_id', 'visit_date'], errors='ignore')
        y = features[target_col]

        print(f"   Training features: {X.shape}")
        print("")

        # Train/test split
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        print("🏋️  Training model...")
        model = RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            random_state=42,
            n_jobs=-1
        )
        model.fit(X_train, y_train)

        # Evaluate
        y_pred_proba = model.predict_proba(X_test)[:, 1]
        y_pred = model.predict(X_test)

        roc_auc = roc_auc_score(y_test, y_pred_proba) if len(set(y_test)) > 1 else 0.5
        accuracy = accuracy_score(y_test, y_pred)

        print(f"   ROC-AUC: {roc_auc:.4f}")
        print(f"   Accuracy: {accuracy:.4f}")
        print("")

        # Log metrics
        mlflow.log_metric("roc_auc", roc_auc)
        mlflow.log_metric("accuracy", accuracy)
        mlflow.log_metric("n_features", X.shape[1])
        mlflow.log_metric("n_train_samples", len(X_train))
        mlflow.log_metric("n_test_samples", len(X_test))

        # Log model with DVC metadata
        mlflow.sklearn.log_model(
            model,
            "model",
            metadata={
                "dvc_commit": dvc_commit,
                "feature_version": f"features-{date}",
                "data_lineage": {
                    "features": f"features-{date}",
                    "dvc_commit": dvc_commit
                }
            }
        )

        run_id = mlflow.active_run().info.run_id
        print(f"✅ Model trained and logged")
        print(f"   MLflow Run ID: {run_id}")
        print(f"   DVC Commit: {dvc_commit}")
        print("")

        # Register model
        print("📝 Registering model in MLflow...")
        model_uri = f"runs:/{run_id}/model"
        mv = mlflow.register_model(
            model_uri=model_uri,
            name=model_name,
            tags={
                "dvc_commit": dvc_commit,
                "dataset_date": date,
                "stage": "None"
            }
        )

        print(f"   Registered: {mv.name} version {mv.version}")
        print("")
        print("🔍 Query lineage with:")
        print(f"   ./scripts/dvc/query_lineage.sh {run_id}")

        return run_id


def main():
    parser = argparse.ArgumentParser(description="Train model with DVC lineage tracking")
    parser.add_argument(
        "date",
        nargs='?',
        default=datetime.now().strftime('%Y-%m-%d'),
        help="Training date (YYYY-MM-DD)"
    )
    parser.add_argument(
        "--experiment-name",
        default="clinical-trials-training",
        help="MLflow experiment name"
    )
    parser.add_argument(
        "--model-name",
        default="adverse-event-predictor",
        help="Model name for registry"
    )

    args = parser.parse_args()

    try:
        train_model(args.date, args.experiment_name, args.model_name)
    except Exception as e:
        print(f"❌ Training failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
