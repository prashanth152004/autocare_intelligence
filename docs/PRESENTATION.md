# AutoCare Intelligence — Executive Project Presentation

---

## Slide 1: Problem Statement & Vision
- **Challenge**: Automotive OEMs and dealer networks rely on reactive repairs and fixed mileage schedules, driving high warranty costs, repeat visits, and dealer parts stockouts.
- **Solution**: **AutoCare Intelligence** — an end-to-end connected vehicle telemetry, lakehouse, ML predictive maintenance, and automated decisioning platform.
- **Outcome**: Shift from scheduled maintenance to proactive, data-driven interventions before critical failures occur.

---

## Slide 2: End-to-End Architecture
- **Ingestion & Streaming**: Apache Kafka (`vehicle-telemetry`, `vehicle-diagnostics`, `vehicle-alerts`, DLQ) + `TelemetryStreamProcessor` (dedup, late-event watermarks, retries).
- **Lakehouse**: MinIO + Date-partitioned Bronze JSONL -> PySpark Silver cleansing -> PostgreSQL Star Schema (`dw.dim_*`, `dw.fact_*`).
- **Transformations & Orchestration**: 17 dbt models (`staging -> intermediate -> marts`) + 11 Airflow DAGs + 16 automated DQ checks.
- **Intelligence & Automation**: 4 ML/Forecasting models + 4 Business Rules + SMTP/Slack/Teams alerts.
- **Application**: FastAPI JWT/RBAC API + Next.js 14 Dark-Navy Dashboard (17 modules).

---

## Slide 3: Dimensional Warehouse & Data Quality
- Star schema with conformed dimensions (`dim_vehicle`, `dim_dealer`, `dim_model`, `dim_component`, `dim_customer`, `dim_date`) and 4 fact tables at clean grains (`fact_telemetry`, `fact_service`, `fact_warranty`, `fact_parts`).
- Prevents fan-out double-counting via pre-aggregated CTEs.
- 16 automated DQ assertions achieving 100% pass rate on validated fleet records.

---

## Slide 4: Machine Learning & Forecasting Results (Holdout Test Set)
- **Model A (Failure Risk Classifier)**: Precision **0.8589**, Recall **0.8847**, F1 **0.8716**, ROC-AUC **0.9338** on 1,000 held-out test vehicles.
- **Model B (Sensor Anomaly Isolation Forest)**: Trained on 40,000 telemetry events; 0.9164 precision vs stress regime on 10,000 test events.
- **Model C (Service Demand Forecast)**: MAE **12.2 visits/mo**, RMSE **13.79**, MAPE **3.75%** on 4-month chronological holdout.
- **Model D (Warranty Anomaly Detector)**: Flags Z-score & multi-feature claim spikes (catching injected `Inverter Module` & `Battery Pack` surges).

---

## Slide 5: Automated Business Decisioning
1. **Failure Risk > 65%** → Preventive Service Recommendation Alert.
2. **Warranty Spend/Volume Spike** → Engineering Escalation Alert.
3. **Parts Stock < Reorder Threshold** → Dealer Replenishment Alert.
4. **Critical DTC Event** → Auto-created Service Case + Critical Alert + Multi-channel notifications.

---

## Slide 6: Live Demo & Business Impact
- Live event traced end-to-end: Kafka Producer → Consumer → Bronze/Silver/Warehouse → Anomaly Scoring → Auto Service Case → Frontend Alert Acknowledgement & Audit Log.
- **Cloud Readiness**: Containerized via Docker Compose; GCP Cloud Run + Cloud SQL + BigQuery + Pub/Sub architecture estimated at \$208–\$292/mo.
