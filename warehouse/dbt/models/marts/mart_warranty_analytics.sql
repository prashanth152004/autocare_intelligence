SELECT
    component,
    dealer_id,
    claim_month,
    claim_count,
    total_claim_usd,
    avg_claim_usd,
    anomaly_claim_count
FROM {{ ref('int_warranty_analysis') }}
