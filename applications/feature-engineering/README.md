# Feature engineering

The PySpark pipeline builds rolling vital-sign statistics, point-in-time lab and medication features, patient context and derived features, then attaches a 24-hour forward label. [features.yaml](config/features.yaml) defines feature groups, 1-, 6- and 24-hour rolling windows, the label window and how many earlier days of labs and medications are loaded. Vitals are required. Labs and medications are optional. Adverse events are required to build labels.

From the repository root:

```bash
./pipeline-manager.sh --start --level 3
docker compose logs --tail 50 feature-engineering
./pipeline-manager.sh --monitor-feature-pipeline --level 3
```

Set `PROCESS_DATE` (YYYY-MM-DD) before starting the feature-engineering service to select a date. The application defaults to the current UTC date and fails early on a malformed value.

## Label

`adverse_event_24h` is 1 when the patient has an adverse event after the row's own timestamp and no later than 24 hours after it. Events at or before the timestamp never count, and the window crosses midnight: adverse-event partitions for the following day are loaded. A row whose 24-hour follow-up is not yet complete (`timestamp + 24h > LABEL_AS_OF`, default the current UTC time) gets a null label and `label_follow_up_complete = false`; training excludes those rows.

The run fails when no adverse-event partition exists for the label window, instead of labelling every row negative. Set `ALLOW_NO_ADVERSE_EVENTS=true` only when the period genuinely had no events. Read errors are never swallowed.

## Point-in-time features

A lab or medication record is visible to a vitals row only when its time is at or before the row's timestamp. Recency features (`lab_<test>_days_since_last`, `days_on_current_med`) are measured from the row timestamp, not the run date, and are null when no earlier record exists. `days_since_enrollment` is the number of days since the patient's first observation in the loaded vitals, because enrollment dates are not in the Silver data. The plain-pandas statement of these rules is in [labeling.py](features/labeling.py) and [point_in_time.py](features/point_in_time.py).

## Outputs

| Output | Location |
| --- | --- |
| Offline features | Snappy-compressed Parquet at `s3a://<S3_BUCKET>/features/offline/date=YYYY-MM-DD/`, overwritten per date |
| Online features | Redis hash at `patient:{patient_id}:features`, TTL 72 hours |
| Feature metadata | `/app/data/feature_metadata.json` in the container |

The online store holds one feature set per patient: the row with the greatest timestamp. A write is rejected inside Redis when it holds a newer `updated_at_ms`, so replaying an older date never replaces newer features. Any failed Redis write fails the run.

## Environment

`S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` (set together), `S3_BUCKET`, `REDIS_HOST`, `REDIS_PORT`, `REDIS_PASSWORD`, `PROCESS_DATE`, `LABEL_AS_OF`, `ALLOW_NO_ADVERSE_EVENTS`. None has a credential default.

Query the offline store with `./pipeline-manager.sh --query-offline-features --level 3`. Query an online patient with `./pipeline-manager.sh --query-online-features <patient_id> --level 3` or use Redis Insight at http://localhost:5540. See the [feature-store design](../../docs/product-requirement/feature-store.md) for read and write paths.
