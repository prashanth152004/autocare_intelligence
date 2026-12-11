WITH base AS (
    SELECT
        *,
        GREATEST(
            0.0,
            LEAST(
                100.0,
                100.0
                - (GREATEST(0, avg_temp - 86.0) * 1.4)
                - (GREATEST(0, avg_vibration - 0.30) * 32.0)
                - (GREATEST(0, 12.6 - avg_battery) * 14.0)
                - (critical_diag_count * 10.0)
                - (high_diag_count * 4.0)
                - (anomaly_events * 2.5)
            )
        ) AS health_score
    FROM {{ ref('int_vehicle_health') }}
)
SELECT
    vehicle_id,
    model,
    variant,
    powertrain,
    dealer_id,
    vehicle_age_days,
    odometer_km,
    status,
    telemetry_count,
    avg_temp,
    max_temp,
    avg_rpm,
    avg_battery,
    avg_vibration,
    anomaly_events,
    diag_count,
    critical_diag_count,
    service_count,
    total_service_cost,
    ROUND(health_score::NUMERIC, 2) AS health_score,
    CASE
        WHEN health_score >= 80 THEN 'Healthy'
        WHEN health_score >= 60 THEN 'Moderate Risk'
        WHEN health_score >= 40 THEN 'High Risk'
        ELSE 'Critical'
    END AS health_tier
FROM base
