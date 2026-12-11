# AutoCare Intelligence — Pipeline Failure & Recovery Procedures

## 1. Kafka Stream Consumer Failure / Lag Spike
- **Symptom**: Consumer group lag grows on `vehicle-telemetry` or `kafka-consumer` restarts.
- **Triage**:
  1. Inspect consumer logs (`docker compose logs kafka-consumer`) and DLQ topic `vehicle-telemetry-dlq` + `data/bronze/dlq/`.
  2. Verify PostgreSQL health (`pg_isready`) and connection pool saturation.
- **Recovery**:
  1. Fix malformed producer schema or DB connectivity.
  2. Replay from immutable Bronze JSONL (`data/bronze/telemetry/ingest_date=YYYY-MM-DD/`) or reset Kafka consumer offset (`--reset-offsets --to-datetime ...`) safely — idempotency is guaranteed by `event_id` primary-key deduplication in both `oltp.telemetry_events` and `dw.fact_telemetry`.

## 2. Airflow DAG / Batch ETL Failure
- **Symptom**: `PipelineRun` record logged with `status='FAILED'` and failure callback notification dispatched.
- **Triage**:
  1. Open Pipeline Monitoring (`/pipelines`) or Airflow UI (`http://localhost:8080`) to inspect the failed task log.
  2. Check Data Quality report (`/data-quality`) for schema or FK violations.
- **Recovery**:
  1. Clear the failed Airflow task (`airflow tasks clear <dag_id> -t <task_id> -s <date>`) or re-run `python -m streaming.lakehouse`.
  2. All ingestion, Silver cleansing, and warehouse loaders are **idempotent** (`_bulk_insert_ignore`), so re-running never creates duplicate records.

## 3. Data Quality Check Failure
- **Symptom**: `quality_percentage < 100%` or `status='FAIL'` on referential integrity or sensor bounds.
- **Recovery**:
  1. Inspect rejected records in `data/bronze/dlq/` (`*_rejected.csv` or `stream_dlq_*.jsonl`).
  2. Re-run `python -m streaming.spark_processor` after upstream fix, then re-execute `python -m orchestration.data_quality`.

## 4. ML Model Artifact Corruption / Drift
- **Recovery**:
  1. Trigger retraining via `POST /api/ml/retrain` or `python -m ml.train_models`.
  2. Verify holdout test metrics in `ml/artifacts/model_evaluation_report.json` before promoting to decision rules.
