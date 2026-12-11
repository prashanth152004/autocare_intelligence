-- =============================================================================
-- AutoCare Intelligence — Analytical SQL Queries (Star Schema, No Double-Count)
-- =============================================================================

-- 1. Service Frequency & Repeat Rate by Vehicle Model
WITH vehicle_service_agg AS (
    SELECT
        fs.vehicle_sk,
        COUNT(*) AS service_visits,
        SUM(fs.cost_usd) AS total_service_cost,
        SUM(fs.repeat_visit_flag) AS repeat_visits
    FROM dw.fact_service fs
    GROUP BY fs.vehicle_sk
)
SELECT
    dm.model_name,
    dm.variant,
    COUNT(DISTINCT dv.vehicle_sk) AS fleet_count,
    COALESCE(SUM(vsa.service_visits), 0) AS total_visits,
    ROUND(COALESCE(SUM(vsa.service_visits), 0)::NUMERIC / NULLIF(COUNT(DISTINCT dv.vehicle_sk), 0), 2) AS avg_services_per_vehicle,
    ROUND(100.0 * COALESCE(SUM(vsa.repeat_visits), 0) / NULLIF(SUM(vsa.service_visits), 0), 2) AS repeat_rate_pct
FROM dw.dim_vehicle dv
JOIN dw.dim_model dm ON dv.model_sk = dm.model_sk
LEFT JOIN vehicle_service_agg vsa ON dv.vehicle_sk = vsa.vehicle_sk
GROUP BY dm.model_name, dm.variant
ORDER BY total_visits DESC;

-- 2. Warranty Expenditure & Anomaly Share by Component
SELECT
    dc.component_name,
    dc.system_category,
    COUNT(fw.warranty_sk) AS claim_count,
    ROUND(SUM(fw.claim_amount_usd), 2) AS total_warranty_usd,
    ROUND(AVG(fw.claim_amount_usd), 2) AS avg_claim_usd,
    SUM(CASE WHEN fw.is_anomaly THEN 1 ELSE 0 END) AS anomalous_claims
FROM dw.fact_warranty fw
JOIN dw.dim_component dc ON fw.component_sk = dc.component_sk
GROUP BY dc.component_name, dc.system_category
ORDER BY total_warranty_usd DESC;

-- 3. Dealer Performance Scorecard (Pre-aggregated Service + Warranty CTEs to avoid fan-out)
WITH dealer_service AS (
    SELECT
        dealer_sk,
        COUNT(*) AS total_services,
        ROUND(AVG(cost_usd), 2) AS avg_service_cost,
        ROUND(AVG(turnaround_hours), 2) AS avg_turnaround_hrs,
        ROUND(100.0 * SUM(repeat_visit_flag) / NULLIF(COUNT(*), 0), 2) AS repeat_rate_pct
    FROM dw.fact_service
    GROUP BY dealer_sk
),
dealer_warranty AS (
    SELECT
        dealer_sk,
        COUNT(*) AS warranty_claims,
        ROUND(SUM(claim_amount_usd), 2) AS total_warranty_usd
    FROM dw.fact_warranty
    GROUP BY dealer_sk
)
SELECT
    dd.dealer_id,
    dd.dealer_name,
    dd.region,
    dd.tier,
    COALESCE(ds.total_services, 0) AS total_services,
    COALESCE(ds.avg_service_cost, 0) AS avg_service_cost,
    COALESCE(ds.avg_turnaround_hrs, 0) AS avg_turnaround_hrs,
    COALESCE(ds.repeat_rate_pct, 0) AS repeat_rate_pct,
    COALESCE(dw_agg.warranty_claims, 0) AS warranty_claims,
    COALESCE(dw_agg.total_warranty_usd, 0) AS total_warranty_usd
FROM dw.dim_dealer dd
LEFT JOIN dealer_service ds ON dd.dealer_sk = ds.dealer_sk
LEFT JOIN dealer_warranty dw_agg ON dd.dealer_sk = dw_agg.dealer_sk
ORDER BY total_services DESC;

-- 4. Parts Shortage Risk & Replenishment Priority
SELECT
    dd.dealer_id,
    dd.dealer_name,
    dc.component_name,
    fp.stock_on_hand,
    fp.reorder_threshold,
    fp.estimated_monthly_demand,
    fp.lead_time_days,
    fp.shortage_gap
FROM dw.fact_parts fp
JOIN dw.dim_dealer dd ON fp.dealer_sk = dd.dealer_sk
JOIN dw.dim_component dc ON fp.component_sk = dc.component_sk
WHERE fp.stock_on_hand < fp.reorder_threshold
ORDER BY fp.shortage_gap DESC, fp.lead_time_days DESC;
