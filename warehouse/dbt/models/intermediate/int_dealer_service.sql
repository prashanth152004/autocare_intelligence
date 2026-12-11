SELECT
    dealer_id,
    COUNT(*) AS total_services,
    ROUND(SUM(cost_usd)::NUMERIC, 2) AS total_service_revenue_usd,
    ROUND(AVG(cost_usd)::NUMERIC, 2) AS avg_service_cost_usd,
    ROUND(AVG(turnaround_hours)::NUMERIC, 2) AS avg_turnaround_hours,
    SUM(CASE WHEN repeat_visit THEN 1 ELSE 0 END) AS repeat_visits,
    ROUND(100.0 * SUM(CASE WHEN repeat_visit THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0), 2) AS repeat_rate_pct
FROM {{ ref('stg_service') }}
GROUP BY dealer_id
