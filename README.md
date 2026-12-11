# AutoCare Intelligence
### Enterprise Connected Vehicle & Predictive Maintenance Analytics Platform

**AutoCare Intelligence** is an end-to-end connected automotive analytics platform integrating real-time Kafka telemetry streaming, Bronze/Silver/Gold lakehouse processing, a PostgreSQL Star Schema warehouse, dbt transformations, Apache Airflow orchestration, 4 Machine Learning & Forecasting models, an automated 4-rule Decision Engine with multi-channel notifications, a FastAPI RBAC backend, and a 17-module Next.js enterprise dashboard.

---

## Architecture Overview

`Source Data` → `Kafka Streaming` → `Bronze Lake (MinIO / JSONL)` → `PySpark Silver Cleansing` → `PostgreSQL Warehouse (oltp + dw Star Schema)` → `dbt Models` → `ML & Forecasting` → `Decision Engine (Rules 1-4)` → `FastAPI (JWT/RBAC)` → `Next.js Dashboard`

See detailed diagrams & documentation:
- [System Architecture](docs/ARCHITECTURE.md)
- [ERD & Star Schema](docs/ERD_AND_STAR_SCHEMA.md)
- [Data Dictionary](docs/DATA_DICTIONARY.md)
- [Cloud Deployment & Cost Estimate](docs/CLOUD_DEPLOYMENT.md)
- [Pipeline Recovery Runbook](docs/PIPELINE_RECOVERY.md)
- [Presentation & Demo Script](docs/DEMO_SCRIPT.md)
- [Interview Prep & 2-Min Pitch](docs/INTERVIEW_PREP.md)

---

## Demo User Credentials (Development Only)

> **Security Note**: Never commit production secrets. Copy `.env.example` to `.env` before running in production and rotate `JWT_SECRET_KEY`.

| Role | Username | Password | Scope |
|---|---|---|---|
| **Admin** | `admin` | `Admin@AutoCare2026` | Full system, users, pipelines, settings |
| **Dealer Manager** | `dealer_mgr` | `Dealer@AutoCare2026` | Dealer `DLR-001` ops, parts, services |
| **Service Engineer** | `engineer` | `Engineer@AutoCare2026` | Diagnostics, ML predictions, service cases |
| **Analyst** | `analyst` | `Analyst@AutoCare2026` | BI dashboards, forecasting, DQ, reports |

---

## Quick Start — Option A: Full Docker Compose Stack

```bash
cp .env.example .env
docker compose up --build
```

Services exposed (Browser Web UIs):
- **Next.js Dashboard**: `http://localhost:3000`
- **FastAPI Swagger / OpenAPI**: `http://localhost:8000/docs`
- **Spark Master Web UI**: `http://localhost:8081` *(Note: port `7077` is Spark's binary RPC protocol `spark://localhost:7077`, not HTTP)*
- **Airflow UI**: `http://localhost:8080` *(or `http://localhost:8082` when `AIRFLOW_PORT=8082` in `.env`)*
- **PostgreSQL Web UI (Adminer)**: `http://localhost:8083` *(Note: port `5432` is PostgreSQL's TCP/SQL port, not HTTP)*
- **Kafka Web UI**: `http://localhost:8084` *(Note: port `19092` is Kafka's binary broker port, not HTTP)*
- **MinIO Console**: `http://localhost:9001`

Stop services while **preserving persistent database, Kafka, and MinIO volumes**:
```bash
docker compose stop   # or: docker compose down (keeps named volumes pg_data, kafka_data, minio_data)
```

---

## Quick Start — Option B: Local Standalone Development (No Docker Required)

1. **Setup Python & install dependencies**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **Generate synthetic datasets, load Bronze/Silver/Warehouse, train ML & evaluate rules**:
   ```bash
   python data/generator/generate_datasets.py
   python -m streaming.lakehouse
   python -m ml.train_models
   python -m automation.decision_engine
   python -m orchestration.data_quality
   ```
3. **Start FastAPI Backend**:
   ```bash
   uvicorn backend.app.main:app --reload --port 8000
   ```
4. **Start Next.js Frontend**:
   ```bash
   cd frontend && npm install && npm run dev
   ```
5. **Run Full Test Suite**:
   ```bash
   pytest -v
   ```
