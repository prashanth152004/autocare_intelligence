SELECT
    claim_id,
    vehicle_id,
    dealer_id,
    TRIM(component) AS component,
    claim_date,
    DATE_TRUNC('month', claim_date)::DATE AS claim_month,
    amount AS claim_amount_usd,
    status AS claim_status,
    is_anomaly,
    anomaly_reason
FROM {{ source('oltp', 'warranty_claims') }}
WHERE amount >= 0
