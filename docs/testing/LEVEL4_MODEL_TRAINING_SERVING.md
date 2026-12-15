# Verify model training and serving

## Train and register a model

1. Populate the MinIO offline feature store with the [Level 3 procedure](LEVEL0-4_TEST_GUIDE.md#level-3-feature-engineering). Set the date range in [model_config.yaml](../../applications/ml-training/configs/model_config.yaml) to match the available partitions and check that the data contains both label classes.
2. Start the [MLflow tracking service](../deployment/mlflow_setup.md). Run training from the repository root:

   ```bash
   docker compose run --build --no-deps ml-training python train.py
   ```

3. Open http://localhost:5050 and inspect the `clinical_adverse_events` experiment. Check validation metrics and the artifacts for the selected run. Confirm that `adverse-event-predictor` has a registered version. The training job attempts registration and logs a warning if it fails.
4. Transition the chosen registered version to the `Production` registry stage in MLflow. The Compose serving container selects that stage via `MODEL_STAGE`.

## Start serving and send a prediction

```bash
docker compose up -d model-serving
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/ready
```

Use the selected run's input signature or a feature row with the training feature columns to prepare `prediction.json`. The request has a `records` array with one or more objects. Each object has a `features` map of feature names to numeric values. `patient_id`, `timestamp` and `metadata` are optional. Match the names and count to the loaded model. The number of features depends on the run.

```bash
curl -fsS http://localhost:8000/v1/predict \
  -H 'Content-Type: application/json' --data-binary @prediction.json
```

If `MODEL_API_KEY` is set, add the `X-API-Key` header. The response includes the model version, per-record probabilities and classes, and a `cached` flag. Repeat the same request with caching enabled and Redis reachable to check the cache. Use `POST /model/reload` to reload from the configured stage. Open http://localhost:8000/docs for the API schema.

If serving fails on startup, check `docker compose logs model-serving` for registry and artifact loading errors. If `/health` reports an enabled but unreachable cache, check Redis with `docker compose exec redis redis-cli ping`.
