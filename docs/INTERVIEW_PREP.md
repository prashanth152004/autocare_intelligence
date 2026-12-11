# AutoCare Intelligence — Technical Interview Preparation Guide

## 2-Minute Interview Project Pitch

> "I built **AutoCare Intelligence**, an end-to-end connected vehicle analytics and predictive maintenance platform designed to help automotive OEMs and dealer networks move from reactive repairs to proactive, data-driven maintenance.
>
> On the data engineering side, vehicle telemetry and diagnostic trouble codes flow through **Apache Kafka** into an immutable date-partitioned **Bronze data lake** (MinIO/JSONL), get cleansed and deduplicated in a **PySpark Silver layer**, and land in a **PostgreSQL Star Schema warehouse** (`dw.dim_*` and `dw.fact_*`) transformed by **dbt** and orchestrated by **11 Apache Airflow DAGs** with 16 automated data quality assertions.
>
> On the intelligence side, I trained four reproducible models on held-out test splits: an **XGBoost/HistGradientBoosting Failure Risk classifier** (0.93 ROC-AUC, 0.87 F1), an **Isolation Forest Sensor Anomaly detector**, a **Time-Series Service Demand Forecaster** (3.75% MAPE), and a **Warranty Anomaly detector**. These feed a **4-rule Decision Engine** that auto-creates service cases, engineering escalation alerts, and parts replenishment alerts with deduplication and SMTP/Slack/Teams notifications.
>
> Finally, everything is served through a **FastAPI** backend with PyJWT and 4-role RBAC into a **Next.js + TypeScript + Recharts** enterprise dashboard with 17 functional modules, containerized via Docker Compose with GitHub Actions CI/CD."

---

## Core Technical Q&A

### 1. How do you handle telemetry at scale?
We decouple ingestion from processing using **Apache Kafka** partitioned by `vehicle_id` (preserving per-vehicle ordering while scaling horizontally across consumer group workers). Raw events land append-only in partitioned **Bronze storage** (MinIO/GCS), while **PySpark** micro-batches perform vectorized cleansing and aggregations before loading partitioned **PostgreSQL/BigQuery** fact tables.

### 2. How do you deal with concept drift?
We monitor both **data drift** (rolling distributions of temperature, RPM, vibration, battery via our DQ & ML monitoring layer) and **prediction drift** (positive risk-rate shifts and calibration against actual subsequent service outcomes). Scheduled Airflow DAGs (`autocare_ml_model_training` / `autocare_model_refresh`) retrain models on sliding time windows and validate holdout ROC-AUC/F1 before promoting artifacts.

### 3. How do you define failure labels?
Because real field telemetry wasn't attached to this environment, we explicitly defined a **documented synthetic proxy label**: `1` if a vehicle experienced a `Critical` diagnostic code or an unscheduled `Failure Inspection & Replacement` service visit; `0` otherwise. Crucially, to prevent **target leakage**, those target events are excluded from the input feature matrix (which only uses vehicle age, odometer, sensor aggregates, and early Low/Medium DTC counts).

### 4. How do you validate predictive maintenance models?
We use a **60% train / 20% validation / 20% holdout test split**. Validation probabilities select the optimal decision threshold maximizing F1, while **Precision, Recall, F1, ROC-AUC, and Confusion Matrix** are computed strictly on the untouched 20% test set. For time-series forecasting (Model C), we use a **chronological holdout** (last 4 months) rather than random splitting to prevent temporal leakage.

### 5. How do you reduce false service recommendations?
Three mechanisms work together: (1) validation-set threshold tuning (`selected_threshold = 0.55`) plus configurable business rule thresholds (`FAILURE_RISK_THRESHOLD = 0.65`), (2) requiring multi-signal corroboration in health scoring, and (3) **alert deduplication keys** (`dedup_key`) so active conditions don't spam dealers with duplicate tickets.

### 6. Why did you choose a star schema?
A Star Schema separates conformed descriptive dimensions (`dim_vehicle`, `dim_dealer`, `dim_model`, `dim_component`, `dim_customer`, `dim_date`) from granular measurable facts (`fact_telemetry`, `fact_service`, `fact_warranty`, `fact_parts`). It simplifies BI queries, enforces clear grain per fact table, and avoids fan-out double-counting when combining metrics via pre-aggregated CTEs.

### 7. How do you prevent duplicate event processing?
Multi-layered idempotency: (1) an in-memory LRU cache (`OrderedDict`) of recent `event_id`s in `TelemetryStreamProcessor`, (2) primary-key uniqueness constraints (`event_id`) in OLTP and Star Schema tables, (3) `ROW_NUMBER()` window deduplication in PySpark Silver processing, and (4) Kafka manual offset commits only after successful DB persistence.

### 8. How do you handle late or out-of-order events?
`TelemetryStreamProcessor` tracks a per-vehicle event-time watermark (`_vehicle_watermarks[vehicle_id]`). Events arriving older than `late_threshold_seconds` (300s) or behind the vehicle's watermark are flagged `is_late_event=True`, still persisted accurately by **event timestamp** (not ingestion time), and handled idempotently in dbt incremental models.

### 9. How would you scale the solution by 10x?
Increase Kafka topic partitions (e.g., 32–64 partitions keyed by `vehicle_id`) and scale `kafka-consumer` replicas; move analytical storage from single-node PostgreSQL to **BigQuery** (or TimescaleDB/ClickHouse for telemetry time-series) and **Dataproc Serverless** for PySpark; put Cloud Run autoscaling in front of FastAPI with Redis caching for `/api/dashboard`.

### 10. How would you reduce cloud costs?
Use **Cloud Scheduler + Cloud Run Jobs** instead of an always-on Cloud Composer cluster (saving ~\$300/mo), partition & cluster BigQuery/GCS tables by `event_date` with lifecycle tiering (Standard -> Nearline -> Coldline for Bronze), downsample nominal telemetry at the edge while streaming high-frequency bursts on anomalies, and keep Cloud SQL rightsized for hot OLTP state only.

### 11. How do you test the end-to-end pipeline?
Our `pytest` suite verifies dataset referential integrity, Bronze/Silver cleansing & DLQ rejection, stream deduplication & late-event flagging, all 16 DQ assertions, ML artifact training & prediction output, all 4 automation rules + alert deduplication, FastAPI auth/RBAC/endpoints, and an end-to-end lifecycle test from telemetry event ingestion to alert creation and acknowledgement.

### 12. What would you monitor in production?
(1) Kafka consumer group lag & DLQ message rate, (2) API p95/p99 latency & 5xx error rates, (3) Airflow DAG SLA misses & task failure alerts, (4) Data Quality pass percentage & freshness lag, (5) ML prediction drift & alert false-positive acknowledgement rates.
