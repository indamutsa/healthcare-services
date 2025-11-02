# Data Flow Blueprint

The diagram below outlines how clinical data is **designed** to move across the platform. In the current compose environment, stages up to feature generation run end-to-end; the remaining hops depend on external Kubeflow, MLflow, KServe, and Alertmanager services and therefore pause once artifacts are produced. Treat the arrows annotated as *(manual)* as hand-offs that still need a cluster integration step.

```
External Systems
   │
   ├─> Clinical Gateway REST API
   │        │
   │        └─> Kafka topic `clinical-events`
   │                │
   │                └─> Bronze storage (MinIO `bronze/` + DVC commit)
   │                         │
   │                         └─> Spark streaming job `bronze_to_silver`
   │                                 │
   │                                 └─> Silver tables (MinIO `silver/`)
   │                                         │
   │                                         └─> Batch job `silver_to_gold`
   │                                                 │
   │                                                 └─> Gold aggregates (MinIO `gold/`)
   │                                                         │
   │                                                         └─> Feature pipelines (Level 3)
   │                                                                 │
   │                                                                 ├─> Offline features (MinIO `features/offline`) *(compose writes to local volume, sync to MinIO manually)*
   │                                                                 └─> Online features (Redis `features:*`) *(manual warm-up)*
   │                                                                          │
   │                                                                          └─> Model serving (KServe / FastAPI) *(FastAPI local; KServe deploy requires Kubernetes)*
   │                                                                                   │
   │                                                                                   └─> Predictions + feedback stream *(Redis/Prometheus wiring pending)*
   │                                                                                           │
   │                                                                                           ├─> Redis `predictions:*`
   │                                                                                           └─> EvidentlyAI drift monitors *(Alertmanager integration requires live service)*
   │                                                                                                   │
   │                                                                                                   └─> Airflow/Kubeflow retraining DAG *(trigger emits manifests; Kubeflow run needs API access)*
   │                                                                                                           │
   │                                                                                                           └─> Updated model packages (MLflow + DVC) *(MLflow auto-registration pending cluster connectivity)*
   │                                                                                                                   │
   │                                                                                                                   └─> Argo Rollouts deployment (Level 7) *(manual apply in current stack)*
```

## Current Implementation Snapshot
- **Bronze → Feature artifacts**: Airflow’s `clinical_data_pipeline` orchestrates validation, Spark-compatible transforms (dummy operator without Spark), and local parquet outputs that can be pushed to MinIO or DVC manually (`orchestration/airflow/dags/data_pipeline.py`).
- **Data Versioning**: The hourly integrated DAG attempts DVC commits, but the commands rely on git credentials and a configured remote (`create_dvc_version` in `integrated_mlops_pipeline.py:99-148`).
- **Kubeflow Training**: Component scripts generate models locally; the DAG submission expects a reachable Kubeflow API and pauses with a `time.sleep` loop otherwise (`integrated_mlops_pipeline.py:205-276`).
- **MLflow Registry**: Registration is queued once Kubeflow returns artifacts, yet it requires the MLflow backend to be reachable and writable (`integrated_mlops_pipeline.py:329-418`).
- **Serving & Progressive Delivery**: Manifests for KServe and Argo Rollouts are rendered, but `kubectl apply` only succeeds when pointed at a Kubernetes cluster (`integrated_mlops_pipeline.py:466-656`).
- **Monitoring & Alerts**: Monitoring DAGs read the evaluation artifacts and summaries generated earlier; posting to Alertmanager is best-effort and logs warnings if the endpoint is unavailable (`model_monitoring.py:1-200`).

## Observability Hooks
- Kafka offsets, Spark job success, and MinIO write volumes feed Prometheus metrics when those exporters are running; in the compose profile many operators fall back to static health checks.
- DVC pushes emit lineage hashes once `scripts/dvc/*.sh` scripts are run manually or via the dedicated Airflow DAG.
- EvidentlyAI drift monitors write JSON reports locally. Alertmanager notifications require the `ALERTMANAGER_URL` endpoint to exist.

## Change Control Safeguards
- Every Airflow transformation writes a structured artifact (validation report, feature summary, evaluation metrics) alongside timestamps.
- DVC commits and git tags are generated by the automation but still need valid credentials and network access before they succeed.
- Progressive delivery manifests are generated and stored even when cluster access is unavailable, so you can review or apply them manually during migration.

Update this file whenever topics, jobs, or monitoring paths change or when manual steps are replaced with automated integrations.
