-- =============================================================================
-- AutoCare Intelligence — Star Schema Analytical Warehouse (PostgreSQL)
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS dw;

-- ----------------------------
-- Dimension Tables
-- ----------------------------

CREATE TABLE IF NOT EXISTS dw.dim_model (
    model_sk SERIAL PRIMARY KEY,
    model_id VARCHAR(20) UNIQUE NOT NULL,
    model_name VARCHAR(64) NOT NULL,
    variant VARCHAR(64) NOT NULL,
    powertrain VARCHAR(32) NOT NULL,
    launch_year INTEGER NOT NULL,
    msrp_usd NUMERIC(12, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS dw.dim_dealer (
    dealer_sk SERIAL PRIMARY KEY,
    dealer_id VARCHAR(20) UNIQUE NOT NULL,
    dealer_name VARCHAR(120) NOT NULL,
    region VARCHAR(64) NOT NULL,
    city VARCHAR(64) NOT NULL,
    tier VARCHAR(32) NOT NULL,
    service_bays INTEGER NOT NULL,
    sla_target_hours INTEGER NOT NULL,
    rating NUMERIC(3, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS dw.dim_customer (
    customer_sk SERIAL PRIMARY KEY,
    customer_id VARCHAR(20) UNIQUE NOT NULL,
    customer_name VARCHAR(120) NOT NULL,
    segment VARCHAR(64) NOT NULL,
    masked_email VARCHAR(120) NOT NULL,
    masked_phone VARCHAR(32) NOT NULL,
    region VARCHAR(64) NOT NULL
);

CREATE TABLE IF NOT EXISTS dw.dim_component (
    component_sk SERIAL PRIMARY KEY,
    component_id VARCHAR(20) UNIQUE NOT NULL,
    component_name VARCHAR(64) NOT NULL,
    system_category VARCHAR(32) NOT NULL,
    unit_cost_usd NUMERIC(10, 2) NOT NULL,
    base_lead_time_days INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS dw.dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date DATE UNIQUE NOT NULL,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_name VARCHAR(16) NOT NULL,
    week_of_year INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,
    is_weekend BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS dw.dim_vehicle (
    vehicle_sk SERIAL PRIMARY KEY,
    vehicle_id VARCHAR(20) UNIQUE NOT NULL,
    vin VARCHAR(32) UNIQUE NOT NULL,
    model_sk INTEGER NOT NULL REFERENCES dw.dim_model(model_sk),
    dealer_sk INTEGER NOT NULL REFERENCES dw.dim_dealer(dealer_sk),
    customer_sk INTEGER NOT NULL REFERENCES dw.dim_customer(customer_sk),
    manufacture_date DATE NOT NULL,
    warranty_expiry_date DATE NOT NULL,
    odometer_km INTEGER NOT NULL,
    status VARCHAR(32) NOT NULL
);

-- ----------------------------
-- Fact Tables
-- ----------------------------

-- Grain: One validated vehicle telemetry reading event
CREATE TABLE IF NOT EXISTS dw.fact_telemetry (
    telemetry_sk BIGSERIAL PRIMARY KEY,
    event_id VARCHAR(32) UNIQUE NOT NULL,
    vehicle_sk INTEGER NOT NULL REFERENCES dw.dim_vehicle(vehicle_sk),
    date_key INTEGER NOT NULL REFERENCES dw.dim_date(date_key),
    event_timestamp TIMESTAMPTZ NOT NULL,
    rpm INTEGER NOT NULL,
    temperature NUMERIC(6, 2) NOT NULL,
    battery NUMERIC(5, 2) NOT NULL,
    vibration NUMERIC(6, 3) NOT NULL,
    is_anomaly BOOLEAN NOT NULL DEFAULT FALSE,
    anomaly_score NUMERIC(6, 4) NOT NULL DEFAULT 0.0
);

-- Grain: One vehicle service visit
CREATE TABLE IF NOT EXISTS dw.fact_service (
    service_sk BIGSERIAL PRIMARY KEY,
    service_id VARCHAR(32) UNIQUE NOT NULL,
    vehicle_sk INTEGER NOT NULL REFERENCES dw.dim_vehicle(vehicle_sk),
    dealer_sk INTEGER NOT NULL REFERENCES dw.dim_dealer(dealer_sk),
    component_sk INTEGER NOT NULL REFERENCES dw.dim_component(component_sk),
    date_key INTEGER NOT NULL REFERENCES dw.dim_date(date_key),
    cost_usd NUMERIC(12, 2) NOT NULL,
    turnaround_hours NUMERIC(6, 2) NOT NULL,
    repeat_visit_flag INTEGER NOT NULL CHECK (repeat_visit_flag IN (0, 1))
);

-- Grain: One warranty claim
CREATE TABLE IF NOT EXISTS dw.fact_warranty (
    warranty_sk BIGSERIAL PRIMARY KEY,
    claim_id VARCHAR(32) UNIQUE NOT NULL,
    vehicle_sk INTEGER NOT NULL REFERENCES dw.dim_vehicle(vehicle_sk),
    dealer_sk INTEGER NOT NULL REFERENCES dw.dim_dealer(dealer_sk),
    component_sk INTEGER NOT NULL REFERENCES dw.dim_component(component_sk),
    date_key INTEGER NOT NULL REFERENCES dw.dim_date(date_key),
    claim_amount_usd NUMERIC(12, 2) NOT NULL,
    claim_status VARCHAR(32) NOT NULL,
    is_anomaly BOOLEAN NOT NULL DEFAULT FALSE
);

-- Grain: One dealer x component inventory snapshot
CREATE TABLE IF NOT EXISTS dw.fact_parts (
    parts_sk BIGSERIAL PRIMARY KEY,
    part_id VARCHAR(20) UNIQUE NOT NULL,
    dealer_sk INTEGER NOT NULL REFERENCES dw.dim_dealer(dealer_sk),
    component_sk INTEGER NOT NULL REFERENCES dw.dim_component(component_sk),
    date_key INTEGER NOT NULL REFERENCES dw.dim_date(date_key),
    stock_on_hand INTEGER NOT NULL,
    reorder_threshold INTEGER NOT NULL,
    estimated_monthly_demand INTEGER NOT NULL,
    lead_time_days INTEGER NOT NULL,
    unit_cost_usd NUMERIC(10, 2) NOT NULL,
    shortage_gap INTEGER NOT NULL
);
