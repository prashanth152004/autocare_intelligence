-- =============================================================================
-- AutoCare Intelligence — Indexes & Partitioning Strategy
-- =============================================================================

-- Operational indexes
CREATE INDEX IF NOT EXISTS idx_telemetry_vehicle_ts ON oltp.telemetry_events (vehicle_id, event_timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_telemetry_anomaly ON oltp.telemetry_events (is_anomaly, event_timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_diag_vehicle_sev ON oltp.diagnostic_events (vehicle_id, severity, event_timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_service_vehicle_date ON oltp.service_records (vehicle_id, visit_date DESC);
CREATE INDEX IF NOT EXISTS idx_service_dealer_date ON oltp.service_records (dealer_id, visit_date DESC);
CREATE INDEX IF NOT EXISTS idx_warranty_comp_date ON oltp.warranty_claims (component, claim_date DESC);
CREATE INDEX IF NOT EXISTS idx_parts_dealer_stock ON oltp.spare_parts (dealer_id, stock);
CREATE INDEX IF NOT EXISTS idx_alerts_dedup_status ON oltp.alerts (dedup_key, status);
CREATE INDEX IF NOT EXISTS idx_ml_pred_vehicle ON oltp.ml_predictions (vehicle_id, predicted_at DESC);

-- Star Schema Warehouse Indexes
CREATE INDEX IF NOT EXISTS idx_dw_fact_tel_veh_date ON dw.fact_telemetry (vehicle_sk, date_key);
CREATE INDEX IF NOT EXISTS idx_dw_fact_srv_dlr_date ON dw.fact_service (dealer_sk, date_key);
CREATE INDEX IF NOT EXISTS idx_dw_fact_wrn_cmp_date ON dw.fact_warranty (component_sk, date_key);
CREATE INDEX IF NOT EXISTS idx_dw_fact_prt_dlr_cmp ON dw.fact_parts (dealer_sk, component_sk);
