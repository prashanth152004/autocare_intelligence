SELECT
    vehicle_id,
    vin,
    model_id,
    model,
    variant,
    powertrain,
    manufacture_date,
    CURRENT_DATE - manufacture_date AS vehicle_age_days,
    dealer_id,
    customer_id,
    odometer_km,
    warranty_expiry_date,
    status
FROM {{ source('oltp', 'vehicles') }}
WHERE vehicle_id IS NOT NULL
