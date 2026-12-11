# AutoCare Intelligence — Architecture & 6-Week Implementation Plan

## Phase Checklist & Status

| Phase | Scope | Status |
|---|---|---|
| Phase 1 | Architecture & Repository Setup | Completed |
| Phase 2 | Database Schema & Synthetic Dataset Generation | Completed |
| Phase 3 | Data Ingestion & Bronze / Silver Layers | Completed |
| Phase 4 | Kafka Streaming & PySpark Processing | Completed |
| Phase 5 | PostgreSQL Warehouse & Star Schema Modeling | Completed |
| Phase 6 | dbt Analytical Transformations & Tests | Completed |
| Phase 7 | Airflow Orchestration & Data Quality Checks | Completed |
| Phase 8 | Machine Learning & Forecasting Models | Completed |
| Phase 9 | Automation Decision Engine & Notifications | Completed |
| Phase 10 | FastAPI Backend & JWT/RBAC Authentication | Completed |
| Phase 11 | Next.js Enterprise Dashboard (All 17 Modules) | Completed |
| Phase 12 | Docker & Docker Compose Local Deployment | Completed |
| Phase 13 | GitHub Actions CI/CD & Cloud Deployment Guide | Completed |
| Phase 14 | Comprehensive Testing, Docs, Presentation & Demo Script | Completed |

## 6-Week Delivery Roadmap

### Week 1 — Foundation & Synthetic Data Ecosystem
- Business requirements decomposition (17 modules, 6 core KPIs, 4 ML models, 4 automation rules).
- Modular monorepo layout (`backend/`, `frontend/`, `data/`, `streaming/`, `warehouse/`, `ml/`, `automation/`, `orchestration/`, `tests/`, `docs/`).
- Configurable synthetic data generator producing interconnected datasets (5,000 vehicles, 100 dealers, 50,000 telemetry events, 10,000 diagnostics, 8,000 service visits, 3,000 warranty claims, 500 parts records, plus customers, models, components, dates, service cases, alerts).

### Week 2 — Ingestion, Lakehouse Layers & Warehouse Foundation
- Bronze immutable append-only JSONL/Parquet data lake partitioned by ingestion date (`MinIO` + local lake fallback).
- Silver cleansing layer: schema enforcement, null imputation, business-key deduplication, sensor range sanitization, timestamp standardization, audit columns.
- PostgreSQL OLTP + Star Schema analytical warehouse (`fact_telemetry`, `fact_service`, `fact_warranty`, `fact_parts`, `dim_vehicle`, `dim_customer`, `dim_dealer`, `dim_model`, `dim_component`, `dim_date`).

### Week 3 — Real-Time Streaming, PySpark & dbt
- Apache Kafka producer & consumer (`vehicle-telemetry`, `vehicle-diagnostics`, `vehicle-alerts`, `vehicle-telemetry-dlq`).
- Duplicate prevention, retry with backoff, dead-letter queue, late/out-of-order event handling.
- PySpark Bronze-to-Silver-to-Gold processor.
- Complete dbt project (`staging` -> `intermediate` -> `marts`) with schema & relationship tests.

### Week 4 — ML Intelligence, Forecasting & Automation
- Model A: Failure Risk Prediction (XGBoost / GradientBoosting classifier with real train/val/test evaluation).
- Model B: Sensor Anomaly Detection (Isolation Forest on telemetry signals).
- Model C: Service Demand Forecasting (Time-series regression with seasonal & lag features; MAE/RMSE/MAPE).
- Model D: Warranty Anomaly Detection (Z-score + Isolation Forest on claim frequency and expenditure).
- Decision Engine implementing all 4 mandatory rules with alert deduplication, audit history, SMTP email, and Slack/Teams webhooks.

### Week 5 — FastAPI Backend & Next.js Dashboard
- FastAPI REST + WebSocket/SSE APIs with PyJWT authentication, bcrypt hashing, 4 RBAC roles (`admin`, `dealer_manager`, `service_engineer`, `analyst`), rate limiting, and OpenAPI docs.
- Next.js App Router + TypeScript + Tailwind + Recharts enterprise dark-navy dashboard with all 17 sidebar modules and global filters.

### Week 6 — Containerization, CI/CD, Testing & Presentation
- Multi-service `docker-compose.yml` (Frontend, FastAPI, PostgreSQL, Kafka/KRaft, MinIO, Airflow, Spark).
- GitHub Actions CI/CD pipelines (lint, unit/integration tests, DQ tests, dbt validation, Docker build).
- GCP Cloud Run / BigQuery / GCS / Pub/Sub / Cloud SQL architecture & cost estimation.
- End-to-end test suite, executive presentation, demo video script, and interview prep guide.
