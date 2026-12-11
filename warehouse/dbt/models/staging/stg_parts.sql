SELECT
    part_id,
    part_name,
    component_id,
    TRIM(component) AS component,
    dealer_id,
    stock,
    reorder_threshold,
    estimated_monthly_demand,
    lead_time AS lead_time_days,
    unit_cost_usd,
    GREATEST(0, reorder_threshold - stock) AS shortage_units,
    CASE WHEN stock < reorder_threshold THEN TRUE ELSE FALSE END AS is_low_stock
FROM {{ source('oltp', 'spare_parts') }}
