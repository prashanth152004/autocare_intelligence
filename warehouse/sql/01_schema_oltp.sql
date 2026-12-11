-- =============================================================================
-- AutoCare Intelligence — Operational & Governance Schema (PostgreSQL)
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS oltp;
CREATE SCHEMA IF NOT EXISTS dw;

CREATE TABLE IF NOT EXISTS oltp.users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) UNIQUE NOT NULL,
    email VARCHAR(120) UNIQUE NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL CHECK (role IN ('admin', 'dealer_manager', 'service_engineer', 'analyst')),
    dealer_id VARCHAR(20),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_login_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS oltp.vehicles (
    vehicle_id VARCHAR(20) PRIMARY KEY,
    vin VARCHAR(32) UNIQUE NOT NULL,
    model_id VARCHAR(20) NOT NULL,
    model VARCHAR(64) NOT NULL,
    variant VARCHAR(64) NOT NULL,
    powertrain VARCHAR(32) NOT NULL,
    manufacture_date DATE NOT NULL,
    dealer_id VARCHAR(20) NOT NULL,
    customer_id VARCHAR(20) NOT NULL,
    odometer_km INTEGER NOT NULL DEFAULT 0,
    warranty_expiry_date DATE NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'Active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oltp.telemetry_events (
    event_id VARCHAR(32) PRIMARY KEY,
    vehicle_id VARCHAR(20) NOT NULL REFERENCES oltp.vehicles(vehicle_id),
    event_timestamp TIMESTAMPTZ NOT NULL,
    rpm INTEGER NOT NULL,
    temperature DOUBLE PRECISION NOT NULL,
    battery DOUBLE PRECISION NOT NULL,
    vibration DOUBLE PRECISION NOT NULL,
    is_anomaly BOOLEAN NOT NULL DEFAULT FALSE,
    anomaly_score DOUBLE PRECISION DEFAULT 0.0,
    abnormal_sensor VARCHAR(32),
    ingestion_source VARCHAR(32) NOT NULL DEFAULT 'batch_seed',
    is_late_event BOOLEAN NOT NULL DEFAULT FALSE,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oltp.diagnostic_events (
    diagnostic_id VARCHAR(32) PRIMARY KEY,
    vehicle_id VARCHAR(20) NOT NULL REFERENCES oltp.vehicles(vehicle_id),
    event_timestamp TIMESTAMPTZ NOT NULL,
    code VARCHAR(16) NOT NULL,
    component VARCHAR(64) NOT NULL,
    severity VARCHAR(16) NOT NULL CHECK (severity IN ('Low', 'Medium', 'High', 'Critical')),
    description VARCHAR(255),
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oltp.service_records (
    service_id VARCHAR(32) PRIMARY KEY,
    vehicle_id VARCHAR(20) NOT NULL REFERENCES oltp.vehicles(vehicle_id),
    dealer_id VARCHAR(20) NOT NULL,
    visit_date DATE NOT NULL,
    issue VARCHAR(255) NOT NULL,
    component VARCHAR(64) NOT NULL,
    cost DOUBLE PRECISION NOT NULL,
    turnaround_hours DOUBLE PRECISION NOT NULL,
    repeat_visit BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oltp.warranty_claims (
    claim_id VARCHAR(32) PRIMARY KEY,
    vehicle_id VARCHAR(20) NOT NULL REFERENCES oltp.vehicles(vehicle_id),
    dealer_id VARCHAR(20) NOT NULL,
    component VARCHAR(64) NOT NULL,
    claim_date DATE NOT NULL,
    amount DOUBLE PRECISION NOT NULL,
    status VARCHAR(32) NOT NULL,
    is_anomaly BOOLEAN NOT NULL DEFAULT FALSE,
    anomaly_reason VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oltp.spare_parts (
    part_id VARCHAR(20) PRIMARY KEY,
    part_name VARCHAR(120) NOT NULL,
    component_id VARCHAR(20) NOT NULL,
    component VARCHAR(64) NOT NULL,
    dealer_id VARCHAR(20) NOT NULL,
    stock INTEGER NOT NULL,
    reorder_threshold INTEGER NOT NULL,
    estimated_monthly_demand INTEGER NOT NULL,
    lead_time INTEGER NOT NULL,
    unit_cost_usd DOUBLE PRECISION NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oltp.service_cases (
    case_id VARCHAR(32) PRIMARY KEY,
    vehicle_id VARCHAR(20) NOT NULL REFERENCES oltp.vehicles(vehicle_id),
    dealer_id VARCHAR(20) NOT NULL,
    diagnostic_code VARCHAR(16) NOT NULL,
    component VARCHAR(64) NOT NULL,
    priority VARCHAR(16) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'Open',
    recommended_action VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oltp.alerts (
    alert_id VARCHAR(40) PRIMARY KEY,
    dedup_key VARCHAR(120) NOT NULL,
    rule_name VARCHAR(64) NOT NULL,
    severity VARCHAR(16) NOT NULL CHECK (severity IN ('Low', 'Medium', 'High', 'Critical')),
    status VARCHAR(24) NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'Acknowledged', 'Assigned', 'Resolved')),
    owner VARCHAR(64),
    trigger_reason VARCHAR(500) NOT NULL,
    vehicle_id VARCHAR(20),
    dealer_id VARCHAR(20),
    component VARCHAR(64),
    metadata_json TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oltp.alert_audit_history (
    id SERIAL PRIMARY KEY,
    alert_id VARCHAR(40) NOT NULL REFERENCES oltp.alerts(alert_id) ON DELETE CASCADE,
    action VARCHAR(32) NOT NULL,
    actor VARCHAR(64) NOT NULL,
    notes VARCHAR(500),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oltp.ml_predictions (
    id SERIAL PRIMARY KEY,
    vehicle_id VARCHAR(20) NOT NULL REFERENCES oltp.vehicles(vehicle_id),
    model_version VARCHAR(32) NOT NULL,
    failure_probability DOUBLE PRECISION NOT NULL,
    risk_category VARCHAR(24) NOT NULL,
    health_score DOUBLE PRECISION NOT NULL,
    top_contributing_features TEXT NOT NULL,
    predicted_component VARCHAR(64),
    recommended_action VARCHAR(255) NOT NULL,
    predicted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oltp.dq_check_runs (
    id SERIAL PRIMARY KEY,
    run_id VARCHAR(40) NOT NULL,
    dataset_name VARCHAR(64) NOT NULL,
    check_name VARCHAR(120) NOT NULL,
    records_checked INTEGER NOT NULL,
    passed_count INTEGER NOT NULL,
    failed_count INTEGER NOT NULL,
    status VARCHAR(16) NOT NULL,
    details TEXT,
    checked_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oltp.pipeline_runs (
    id SERIAL PRIMARY KEY,
    dag_id VARCHAR(64) NOT NULL,
    run_id VARCHAR(64) NOT NULL,
    status VARCHAR(24) NOT NULL,
    records_processed INTEGER NOT NULL DEFAULT 0,
    duration_seconds DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    error_message TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS oltp.notification_logs (
    id SERIAL PRIMARY KEY,
    alert_id VARCHAR(40),
    channel VARCHAR(24) NOT NULL,
    recipient VARCHAR(120) NOT NULL,
    status VARCHAR(24) NOT NULL,
    payload_summary VARCHAR(500),
    error_message TEXT,
    sent_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
