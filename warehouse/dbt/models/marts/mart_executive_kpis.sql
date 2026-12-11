WITH health AS (
    SELECT * FROM {{ ref('mart_vehicle_health') }}
),
srv AS (
    SELECT COUNT(*) AS total_services, ROUND(SUM(cost_usd)::NUMERIC, 2) AS total_service_cost FROM {{ ref('stg_service') }}
),
wrn AS (
    SELECT COUNT(*) AS total_claims, ROUND(SUM(claim_amount_usd)::NUMERIC, 2) AS total_warranty_cost FROM {{ ref('stg_warranty') }}
),
prt AS (
    SELECT SUM(estimated_monthly_demand) AS total_parts_demand, SUM(CASE WHEN is_low_stock THEN 1 ELSE 0 END) AS low_stock_parts FROM {{ ref('stg_parts') }}
)
SELECT
    CURRENT_TIMESTAMP AS snapshot_ts,
    COUNT(*) AS total_vehicles,
    SUM(CASE WHEN status = 'Active' THEN 1 ELSE 0 END) AS active_vehicles,
    SUM(CASE WHEN health_tier IN ('High Risk', 'Critical') THEN 1 ELSE 0 END) AS vehicles_at_risk,
    ROUND(AVG(health_score)::NUMERIC, 2) AS avg_health_score,
    (SELECT COUNT(DISTINCT dealer_id) FROM {{ source('dw', 'dim_dealer') }}) AS total_dealers,
    (SELECT total_services FROM srv) AS total_service_visits,
    (SELECT total_warranty_cost FROM wrn) AS total_warranty_cost_usd,
    (SELECT total_parts_demand FROM prt) AS total_parts_demand,
    (SELECT low_stock_parts FROM prt) AS low_stock_parts_count
FROM health
