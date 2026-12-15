# Local MLflow tracking

Compose runs MLflow 2.8.1 on port `5000` in the container and publishes it as `http://localhost:5050`. Other containers use `http://mlflow-server:5000`. PostgreSQL stores tracking metadata. The server's default artifact root is `s3://mlflow-artifacts/`. The training configuration specifies a separate artifact location under `s3://clinical-mlops/mlflow-artifacts/`.

Start the tracking server by itself when the registry has no model yet:

```bash
docker compose up -d minio minio-setup postgres-mlflow mlflow-server
curl -fsS http://localhost:5050/health
```

The container health check uses Python's `urllib.request` to call `http://localhost:5000/health`. If it fails, inspect the container logs and check that PostgreSQL and MinIO are available:

```bash
docker compose ps -a mlflow-server postgres-mlflow minio minio-setup
docker compose logs --tail 50 mlflow-server
docker compose exec mlflow-server python -c \
  "import urllib.request; print(urllib.request.urlopen('http://localhost:5000/health').status)"
```

Training logs run metrics, evaluation plots and any data-quality warnings. It logs model artifacts explicitly. Framework autologging, when enabled, collects metrics and parameters without automatically logging models. Supported model integrations also log feature importance. The logger defines separate helpers for ensemble analysis and cross-validation artifacts. Refer to [the training guide](../testing/LEVEL4_MODEL_TRAINING_SERVING.md) for registry and serving verification.
