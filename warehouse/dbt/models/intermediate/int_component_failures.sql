SELECT
    d.component,
    v.model,
    COUNT(*) AS diagnostic_events,
    SUM(CASE WHEN d.severity = 'Critical' THEN 1 ELSE 0 END) AS critical_events,
    SUM(CASE WHEN d.severity = 'High' THEN 1 ELSE 0 END) AS high_events,
    ROUND(AVG(v.vehicle_age_days)::NUMERIC, 1) AS avg_vehicle_age_days
FROM {{ ref('stg_diagnostics') }} d
JOIN {{ ref('stg_vehicles') }} v ON d.vehicle_id = v.vehicle_id
GROUP BY d.component, v.model
