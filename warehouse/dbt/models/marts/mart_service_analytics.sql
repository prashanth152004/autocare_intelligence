SELECT
    s.visit_month,
    v.model,
    s.component,
    COUNT(*) AS service_visits,
    ROUND(SUM(s.cost_usd)::NUMERIC, 2) AS total_cost_usd,
    ROUND(AVG(s.cost_usd)::NUMERIC, 2) AS avg_cost_usd,
    ROUND(AVG(s.turnaround_hours)::NUMERIC, 2) AS avg_turnaround_hours,
    SUM(CASE WHEN s.repeat_visit THEN 1 ELSE 0 END) AS repeat_visits
FROM {{ ref('stg_service') }} s
JOIN {{ ref('stg_vehicles') }} v ON s.vehicle_id = v.vehicle_id
GROUP BY s.visit_month, v.model, s.component
