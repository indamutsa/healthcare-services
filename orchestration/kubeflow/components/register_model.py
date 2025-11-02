"""
Kubeflow Pipeline Component: Model Registration
Registers trained models in MLflow registry with optional fallback to a local
metadata manifest when MLflow is unavailable.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, NamedTuple, Optional

import mlflow
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient


RegistrationOutputs = NamedTuple(
    "RegistrationOutputs",
    [
        ("model_uri", str),
        ("model_version", str),
        ("run_id", Optional[str]),
    ],
)


def _ensure_registered_model(client: MlflowClient, model_name: str) -> None:
    try:
        client.get_registered_model(model_name)
    except MlflowException:
        client.create_registered_model(model_name)


def _fallback_registration(model_path: Path, model_name: str, reason: str) -> RegistrationOutputs:
    fallback_dir = model_path.parent
    fallback_dir.mkdir(parents=True, exist_ok=True)
    metadata_path = fallback_dir / f"{model_name}_registration.json"
    model_version = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    payload = {
        "model_name": model_name,
        "model_version": model_version,
        "model_path": str(model_path),
        "status": "pending-registration",
        "reason": reason,
        "timestamp": datetime.utcnow().isoformat(),
    }
    metadata_path.write_text(json.dumps(payload, indent=2))
    print(f"⚠️ MLflow unavailable, wrote fallback registration: {metadata_path}")
    return RegistrationOutputs(str(metadata_path), model_version, None)


def register_model(
    model_path: str,
    model_name: str,
    model_version: str = None,
    mlflow_tracking_uri: str = "http://mlflow-server:5000",
    tags: Dict[str, str] = None,
) -> RegistrationOutputs:
    """
    Register a model in MLflow registry

    Args:
        model_path: Path to trained model
        model_name: Name for registered model
        model_version: Explicit model version (auto-generated if omitted)
        mlflow_tracking_uri: MLflow tracking server URI
        tags: Additional tags for the model

    Returns:
        Tuple of (model_uri, model_version, run_id)
    """
    model_file = Path(model_path)
    if not model_file.exists():
        raise FileNotFoundError(f"Cannot register missing model: {model_path}")

    mlflow.set_tracking_uri(mlflow_tracking_uri)
    client = MlflowClient()

    run_name = f"register_{model_name}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
    experiment_name = f"{model_name}_registration"
    experiment = mlflow.get_experiment_by_name(experiment_name)
    if experiment is None:
        experiment_id = mlflow.create_experiment(experiment_name)
    else:
        experiment_id = experiment.experiment_id

    try:
        with mlflow.start_run(run_name=run_name, experiment_id=experiment_id) as run:
            mlflow.log_param("model_name", model_name)
            mlflow.log_param("model_path", str(model_file))
            if tags:
                mlflow.set_tags(tags)

            mlflow.log_artifact(str(model_file), artifact_path="model")

            artifact_name = model_file.name
            logged_model_uri = mlflow.get_artifact_uri(f"model/{artifact_name}")

            _ensure_registered_model(client, model_name)
            registration = mlflow.register_model(logged_model_uri, model_name)

            if model_version:
                client.transition_model_version_stage(
                    name=model_name,
                    version=registration.version,
                    stage="Staging",
                )

            model_uri = f"models:/{model_name}/{registration.version}"
            print(f"✅ Model registered: {model_uri}")

            return RegistrationOutputs(model_uri, str(registration.version), run.info.run_id)

    except Exception as exc:
        return _fallback_registration(model_file, model_name, reason=str(exc))


if __name__ == "__main__":
    result = register_model(
        model_path="/models/clinical_model.pkl",
        model_name="clinical_trial_predictor",
    )
    print(f"Registration complete: {result}")
