"""
Data preprocessing pipeline.

Imputation and scaling are one fitted scikit-learn Pipeline. The same fitted
object is placed in front of the winning classifier in the registered artifact,
so serving applies exactly the transformation training used.
"""

import joblib
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, RobustScaler, StandardScaler
from typing import Tuple

IMPUTE_STRATEGIES = {"mean", "median", "most_frequent"}
SCALERS = {"standard": StandardScaler, "minmax": MinMaxScaler, "robust": RobustScaler}


class DataPreprocessor:
    """Preprocess features for ML models."""

    def __init__(self, config: dict):
        """
        Initialize preprocessor.

        Args:
            config: Full configuration; the 'preprocessing' section is used
        """
        self.config = config
        self.pipeline = None
        self.feature_names = None

    def _build(self) -> Pipeline:
        strategy = self.config['preprocessing']['missing_strategy']
        scaler = self.config['preprocessing']['scaler']
        if strategy not in IMPUTE_STRATEGIES:
            raise ValueError(f"Unknown missing_strategy: {strategy} (use one of {sorted(IMPUTE_STRATEGIES)})")
        if scaler not in SCALERS:
            raise ValueError(f"Unknown scaler: {scaler} (use one of {sorted(SCALERS)})")
        pipeline = Pipeline([
            # keep_empty_features keeps an all-missing column as a constant instead of
            # silently changing the number of columns between training and serving.
            ("impute", SimpleImputer(strategy=strategy, keep_empty_features=True)),
            ("scale", SCALERS[scaler]()),
        ])
        pipeline.set_output(transform="pandas")
        return pipeline

    def fit_transform(
        self,
        X_train: pd.DataFrame,
        X_val: pd.DataFrame,
        X_test: pd.DataFrame
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        Fit on train only and transform all sets.

        Args:
            X_train: Training features (numeric)
            X_val: Validation features
            X_test: Test features

        Returns:
            Transformed (X_train, X_val, X_test) with the original columns
        """
        print(f"\n{'='*60}")
        print("Preprocessing Features")
        print(f"{'='*60}")

        self.feature_names = X_train.columns.tolist()
        self.pipeline = self._build()
        X_train = self.pipeline.fit_transform(X_train)
        X_val = self.transform(X_val)
        X_test = self.transform(X_test)

        print(f"[OK] Preprocessing completed "
              f"(strategy: {self.config['preprocessing']['missing_strategy']}, "
              f"scaler: {self.config['preprocessing']['scaler']})")
        print(f"  Final shape: {X_train.shape}")

        return X_train, X_val, X_test

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Apply the fitted preprocessing to new rows."""
        if self.pipeline is None:
            raise RuntimeError("Preprocessor is not fitted")
        return self.pipeline.transform(X[self.feature_names])

    def save(self, path: str):
        """Save preprocessor to disk."""
        joblib.dump({
            'pipeline': self.pipeline,
            'feature_names': self.feature_names,
            # Only the preprocessing section: the full config holds S3 settings.
            'preprocessing': self.config['preprocessing']
        }, path)
        print(f"[OK] Preprocessor saved to: {path}")

    def load(self, path: str):
        """Load preprocessor from disk."""
        obj = joblib.load(path)
        self.pipeline = obj['pipeline']
        self.feature_names = obj['feature_names']
        self.config = {'preprocessing': obj['preprocessing']}
        print(f"[OK] Preprocessor loaded from: {path}")
