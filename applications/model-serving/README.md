# Model serving

FastAPI service that loads one registered MLflow model and returns the probability of an adverse event within 24 hours of each feature row.

## Endpoints

| Method and path | Purpose | Authentication |
| --- | --- | --- |
| `POST /v1/predict` | Score one or more feature records | `X-API-Key` must equal `MODEL_API_KEY` when that variable is set |
| `POST /model/reload` | Reload the registered model | `X-Admin-API-Key` must equal `MODEL_ADMIN_API_KEY`; the endpoint is disabled (403) when the variable is unset |
| `GET /health`, `GET /ready` | Liveness and readiness | none |
| `GET /metrics` | Prometheus metrics (`predictions_total`, `prediction_cache_hits_total`, `prediction_cache_misses_total`, `model_requests_total`, `model_failures_total`, `prediction_duration_seconds`) | none; keep it on the internal network |

`MODEL_API_KEY` may stay unset only when you set `ENVIRONMENT=development` for a local run. `ENVIRONMENT` defaults to `production`, and any other `ENVIRONMENT` value makes the service refuse to start without it, and the two keys must differ. Generate both with a random generator and store them in the secret manager or `.env`; never commit them.

## Model contract

The registered artifact (see `applications/ml-training/clinical_artifact`) owns schema validation, the fitted imputer and scaler, and the output. It takes raw feature columns and returns P(adverse event) as floats in `[0, 1]`. A request that lacks a feature named in the model signature is rejected with 422. Output that is not a float vector of the right length in `[0, 1]` is an error, never a score.

The model is loaded by exact registry version (`models:/<MODEL_NAME>/<version>`) for the newest version in `MODEL_STAGE`, and a newer version is picked up every `MODEL_REFRESH_INTERVAL_SECONDS`. Only scikit-learn compatible models are registered, so the image does not include PyTorch.

## Cache

Redis stores one number per key: the score. The key is `prediction-score:v1:<model name>:<model version>:<sha256 of the model's feature values>`. Patient id and metadata come from the current request on every call, so two patients with the same features never see each other's context, and a new model version never reads an older score. Redis connection settings are `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB`, `REDIS_USERNAME`, `REDIS_PASSWORD` and `REDIS_TLS`. Redis errors are treated as cache misses.

## Settings

`MLFLOW_TRACKING_URI`, `MODEL_NAME`, `MODEL_STAGE`, `PREDICTION_THRESHOLD`, `CORS_ALLOW_ORIGINS` (comma-separated; empty disables CORS), `LOG_LEVEL`. Logs carry paths, status codes and durations only, never request bodies or patient identifiers.
