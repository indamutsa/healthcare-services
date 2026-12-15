"""
Individual model training.
"""

import mlflow
import mlflow.sklearn
import mlflow.xgboost
import mlflow.pytorch
import xgboost as xgb
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from typing import Dict

from models.neural_net import NeuralNetworkTrainer
from .evaluator import ModelEvaluator


class ModelTrainer:
    """Train individual models."""
    
    def __init__(self, config: dict, logger):
        """
        Initialize trainer.
        
        Args:
            config: Configuration dictionary
            logger: MLflow logger instance
        """
        self.config = config
        self.logger = logger
        self.evaluator = ModelEvaluator(config['evaluation']['target_recall'])
        self.results = {}
    
    def train_all_models(
        self, X_train, X_val, X_test, y_train, y_val, y_test
    ) -> Dict:
        """
        Train all enabled models.
        
        Returns:
            Dictionary of results per model
        """
        print(f"\n{'='*80}")
        print("TRAINING INDIVIDUAL MODELS")
        print(f"{'='*80}")

        if self.config.get('ensemble', {}).get('enabled'):
            raise ValueError(
                "ensemble.enabled is true, but the ensemble is not part of this training "
                "entry point. Set ensemble.enabled to false."
            )
        
        # Train each enabled model
        if self.config['models']['logistic_regression']['enabled']:
            self._train_logistic_regression(
                X_train, X_val, X_test, y_train, y_val, y_test
            )
        
        if self.config['models']['random_forest']['enabled']:
            self._train_random_forest(
                X_train, X_val, X_test, y_train, y_val, y_test
            )
        
        if self.config['models']['xgboost']['enabled']:
            self._train_xgboost(
                X_train, X_val, X_test, y_train, y_val, y_test
            )
        
        if self.config['models']['neural_network']['enabled']:
            self._train_neural_network(
                X_train, X_val, X_test, y_train, y_val, y_test
            )
        
        return self.results
    
    def _train_logistic_regression(
        self, X_train, X_val, X_test, y_train, y_val, y_test
    ):
        """Train logistic regression."""
        print(f"\n{'-'*60}")
        print("Training: Logistic Regression")
        print(f"{'-'*60}")
        
        with mlflow.start_run(run_name="logistic_regression", nested=True) as run:
            # Get parameters
            params = self.config['models']['logistic_regression']['params']
            
            # Log parameters and tags
            mlflow.log_params(params)
            mlflow.set_tags({'model_type': 'logistic_regression', 'framework': 'sklearn'})
            
            # Train
            model = LogisticRegression(**params)
            model.fit(X_train, y_train)
            
            # Evaluate
            val_metrics, test_metrics = self.evaluator.evaluate(
                model, X_val, y_val, X_test, y_test
            )
            
            # Log everything to MLflow
            self.logger.log_model_results(
                model=model,
                model_name="Logistic Regression",
                model_type='sklearn',
                val_metrics=val_metrics,
                test_metrics=test_metrics,
                X_val=X_val,
                y_val=y_val
            )
            
            # Store results
            self.results['logistic_regression'] = {
                **val_metrics, 'run_id': run.info.run_id, 'registrable': True
            }
            
            print(f"[OK] Logistic Regression - Val AUC: {val_metrics['roc_auc']:.4f}")
    
    def _train_random_forest(
        self, X_train, X_val, X_test, y_train, y_val, y_test
    ):
        """Train random forest."""
        print(f"\n{'-'*60}")
        print("Training: Random Forest")
        print(f"{'-'*60}")
        
        with mlflow.start_run(run_name="random_forest", nested=True) as run:
            # Get parameters
            params = self.config['models']['random_forest']['params']
            
            # Log parameters and tags
            mlflow.log_params(params)
            mlflow.set_tags({'model_type': 'random_forest', 'framework': 'sklearn'})
            
            # Train
            model = RandomForestClassifier(**params)
            model.fit(X_train, y_train)
            
            # Evaluate
            val_metrics, test_metrics = self.evaluator.evaluate(
                model, X_val, y_val, X_test, y_test
            )
            
            # Log everything to MLflow
            self.logger.log_model_results(
                model=model,
                model_name="Random Forest",
                model_type='sklearn',
                val_metrics=val_metrics,
                test_metrics=test_metrics,
                X_val=X_val,
                y_val=y_val
            )
            
            # Store results
            self.results['random_forest'] = {
                **val_metrics, 'run_id': run.info.run_id, 'registrable': True
            }
            
            print(f"[OK] Random Forest - Val AUC: {val_metrics['roc_auc']:.4f}")
    
    def _train_xgboost(
        self, X_train, X_val, X_test, y_train, y_val, y_test
    ):
        """Train XGBoost."""
        print(f"\n{'-'*60}")
        print("Training: XGBoost")
        print(f"{'-'*60}")
        
        with mlflow.start_run(run_name="xgboost", nested=True) as run:
            # Get parameters
            params = self.config['models']['xgboost']['params'].copy()
            n_estimators = params.pop('n_estimators')
            seed = params.pop('seed')
            early_stopping = self.config['models']['xgboost']['early_stopping']
            rounds = early_stopping['rounds'] if early_stopping.get('enabled', True) else None
            
            # Log parameters and tags
            mlflow.log_params({**params, 'n_estimators': n_estimators, 'seed': seed})
            mlflow.set_tags({'model_type': 'xgboost', 'framework': 'sklearn'})
            
            # The scikit-learn API gives predict_proba, which the registered pipeline needs.
            model = xgb.XGBClassifier(
                n_estimators=n_estimators,
                random_state=seed,
                early_stopping_rounds=rounds,
                **params
            )
            model.fit(
                X_train, y_train,
                eval_set=[(X_train, y_train), (X_val, y_val)],
                verbose=False
            )
            
            # Log training history
            history = model.evals_result()
            self.logger.log_training_history({
                'train': history['validation_0'],
                'val': history['validation_1']
            })
            
            # Evaluate
            val_metrics, test_metrics = self.evaluator.evaluate(
                model, X_val, y_val, X_test, y_test
            )
            
            # Log everything to MLflow
            self.logger.log_model_results(
                model=model,
                model_name="XGBoost",
                model_type='sklearn',
                val_metrics=val_metrics,
                test_metrics=test_metrics,
                X_val=X_val,
                y_val=y_val
            )
            
            # Store results
            self.results['xgboost'] = {
                **val_metrics, 'run_id': run.info.run_id, 'registrable': True
            }
            
            print(f"[OK] XGBoost - Val AUC: {val_metrics['roc_auc']:.4f}")
    
    def _train_neural_network(
        self, X_train, X_val, X_test, y_train, y_val, y_test
    ):
        """Train neural network."""
        print(f"\n{'-'*60}")
        print("Training: Neural Network")
        print(f"{'-'*60}")
        
        with mlflow.start_run(run_name="neural_network", nested=True) as run:
            # Log parameters and tags
            mlflow.log_params({
                **self.config['models']['neural_network']['architecture'],
                **self.config['models']['neural_network']['training']
            })
            mlflow.set_tags({'model_type': 'neural_network', 'framework': 'pytorch'})
            
            # Train
            trainer = NeuralNetworkTrainer(self.config)
            model, history = trainer.train(X_train, y_train, X_val, y_val)
            
            # Log training history
            self.logger.log_nn_training_history(history)
            
            # Evaluate
            y_val_pred = trainer.predict(X_val)
            y_test_pred = trainer.predict(X_test)
            val_metrics, test_metrics = self.evaluator.evaluate_predictions(
                y_val, y_val_pred, y_test, y_test_pred
            )
            
            # Log everything to MLflow
            self.logger.log_pytorch_results(
                model=model,
                val_metrics=val_metrics,
                test_metrics=test_metrics,
                y_val=y_val,
                y_val_pred=y_val_pred
            )
            
            # Store results
            # Compared and logged, never registered: the serving image does not ship PyTorch
            # and the artifact does not own preprocessing.
            self.results['neural_network'] = {
                **val_metrics, 'run_id': run.info.run_id, 'registrable': False
            }
            
            print(f"[OK] Neural Network - Val AUC: {val_metrics['roc_auc']:.4f}")