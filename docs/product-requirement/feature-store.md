# Feature store design

The two feature stores use the same computed features but support different access patterns. The offline store retains dated observations for training. The online store retains the most recent row for each updated patient so a client can look up current values.

| Property | Offline store | Online store |
| --- | --- | --- |
| Engine | MinIO with Parquet | Redis hashes |
| Key or path | `features/offline/date=YYYY-MM-DD/` in `clinical-mlops` | `patient:{patient_id}:features` |
| Reads | Scan partitions and prepare time-based splits | Read one patient by ID |
| Updates | Write the date partition | Update the selected patient hash and refresh its TTL |

[features.yaml](../../applications/feature-engineering/config/features.yaml) defines feature groups, output formats, the Redis key template and TTL. The [feature pipeline](../../applications/feature-engineering/pipeline.py) reads Silver records, derives features and labels observations with the 24-hour adverse-event target. If adverse-event data is unavailable, the pipeline assigns zero labels for that run.

The [training pipeline](../../applications/ml-training/training/pipeline.py) reads the offline store. Prediction requests include their own feature map. Redis keys for cached predictions are managed by [the predictor](../../applications/model-serving/predictor.py).

For day-to-day queries and parity checks, see the [feature pipeline commands](../manage-pipeline/LEVEL_BASED_MANAGEMENT_GUIDE.md#level-3-feature-stores).
