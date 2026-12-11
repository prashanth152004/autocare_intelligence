WITH tel_stats AS (
    SELECT
        vehicle_id,
        COUNT(*) AS telemetry_count,
        ROUND(AVG(temperature)::NUMERIC, 2) AS avg_temp,
        MAX(temperature) AS max_temp,
        ROUND(AVG(rpm)::NUMERIC, 1) AS avg_rpm,
        ROUND(AVG(battery)::NUMERIC, 2) AS avg_battery,
        ROUND(AVG(vibration)::NUMERIC, 3) AS avg_vibration,
        SUM(CASE WHEN is_anomaly THEN 1 ELSE 0 END) AS anomaly_events
    FROM {{ ref('stg_telemetry') }}
    GROUP BY vehicle_id
),
diag_stats AS (
    SELECT
        vehicle_id,
        COUNT(*) AS diag_count,
        SUM(CASE WHEN severity = 'Critical' THEN 1 ELSE 0 END) AS critical_diag_count,
        SUM(CASE WHEN severity = 'High' THEN 1 ELSE 0 END) AS high_diag_count
    FROM {{ ref('stg_diagnostics') }}
    GROUP BY vehicle_id
),
srv_stats AS (
    SELECT
        vehicle_id,
        COUNT(*) AS service_count,
        ROUND(SUM(cost_usd)::NUMERIC, 2) AS total_service_cost
    FROM {{ ref('stg_service') }}
    GROUP BY vehicle_id
)
SELECT
    v.vehicle_id,
    v.model,
    v.variant,
    v.powertrain,
    v.dealer_id,
    v.vehicle_age_days,
    v.odometer_km,
    v.status,
    COALESCE(t.telemetry_count, 0) AS telemetry_count,
    COALESCE(t.avg_temp, 84.0) AS avg_temp,
    COALESCE(t.max_temp, 88.0) AS max_temp,
    COALESCE(t.avg_rpm, 2200) AS avg_rpm,
    COALESCE(t.avg_battery, 13.2) AS avg_battery,
    COALESCE(t.avg_vibration, 0.24) AS avg_vibration,
    COALESCE(t.anomaly_events, 0) AS anomaly_events,
    COALESCE(d.diag_count, 0) AS diag_count,
    COALESCE(d.critical_diag_count, 0) AS critical_diag_count,
    COALESCE(d.high_diag_count, 0) AS high_diag_count,
    COALESCE(s.service_count, 0) AS service_count,
    COALESCE(s.total_service_cost, 0) AS total_service_cost
FROM {{ ref('stg_vehicles') }} v
LEFT JOIN tel_stats t ON v.vehicle_id = t.vehicle_id
LEFT JOIN diag_stats d ON v.vehicle_id = d.vehicle_id
LEFT JOIN srv_stats s ON v.vehicle_id = s.vehicle_id
