# AutoCare Intelligence — Live Demonstration Script (20-Step Lifecycle)

**Duration**: ~5–7 minutes | **Goal**: Trace a connected vehicle telemetry event from ingestion through ML, automation, API, and frontend UI.

1. **Start Application**: Run `docker compose up --build` (or local backend `uvicorn backend.app.main:app` + frontend `npm run dev`).
2. **Login & RBAC**: Navigate to `http://localhost:3000/login`, click **Admin** demo account (`admin` / `Admin@AutoCare2026`), sign in, and highlight JWT auth + role badge.
3. **Executive Overview**: Show real DB-backed KPIs (5,000 vehicles, 100 dealers, 8,000 service visits, \$5.11M warranty spend, average health score, and Service vs Warranty trend).
4. **Global Search & Vehicle 360**: Search `VEH-00001` in top bar -> inspect Vehicle 360 sensor charts (Temp, RPM, Battery, Vibration), ML health score, and unified chronological timeline.
5. **Fleet Health Drill-Down**: Open **Fleet Health**, click **Critical** tier card to filter high-risk vehicles, then inspect Model-wise and Dealer-wise risk charts.
6. **Start Kafka Producer & Live Telemetry**: Open **Live Telemetry** (`/live-telemetry`) or run `python -m streaming.kafka_producer --count 20`. Show incoming event count, EPS, and live metrics updating.
7. **Consumer & Lakehouse Persistence**: Show `data/bronze/telemetry/ingest_date=.../*.jsonl`, `data/silver/telemetry/telemetry_clean.csv`, and latest rows appearing in the Live Telemetry table.
8. **Trigger Fault + Critical DTC**: Click **"Inject Fault + Critical DTC"** on Live Telemetry. Point out immediate anomaly detection (`temperature > 99°C`), automatic Service Case creation (Rule 4), and live alert count incrementing in the top-right Notification Bell.
9. **Predictive Maintenance (Models A & B)**: Open **Predictive Maintenance** (`/predictive-maintenance`) to display real holdout Precision/Recall/F1/ROC-AUC, confusion matrix, and feature importances.
10. **Forecasting & Warranty Analytics**: Open **Forecasting** (Model C actual vs predicted + 3-month projection, MAPE 3.75%) and **Warranty Analytics** (Model D anomalous claims filter showing `Inverter Module` spike).
11. **Parts Planning & Dealer Performance**: Show **Parts Planning** low-stock SKUs + recommended reorder quantities, and **Dealer Performance** scorecard drill-down.
12. **Alerts & Audit History**: Open **Alerts & Automation** (`/alerts`), filter Open alerts, click **Ack** on the newly triggered critical alert, then click **History** to verify the immutable `CREATED -> ACKNOWLEDGED` audit trail with actor and timestamp.
13. **Data Quality, Pipelines & Reports**: Show **Data Quality** (16/16 checks passing, 100%), **Pipeline Monitoring** (11 Airflow DAGs + execution log), and download a real PDF/CSV report from **Reports**.
