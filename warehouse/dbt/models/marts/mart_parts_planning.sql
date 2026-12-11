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
    days_of_supply,
    CASE
        WHEN stock < reorder_threshold THEN GREATEST(reorder_threshold * 2 - stock, estimated_monthly_demand)
        ELSE 0
    END AS recommended_order_qty
FROM {{ ref('int_parts_demand') }}
