SELECT
    part_id,
    part_name,
    component,
    dealer_id,
    stock,
    reorder_threshold,
    estimated_monthly_demand,
    lead_time_days,
    unit_cost_usd,
    shortage_units,
    is_low_stock,
    ROUND((stock::NUMERIC / NULLIF(estimated_monthly_demand, 0)) * 30.0, 1) AS days_of_supply
FROM {{ ref('stg_parts') }}
