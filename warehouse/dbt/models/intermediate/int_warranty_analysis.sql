SELECT
    w.component,
    w.dealer_id,
    w.claim_month,
    COUNT(*) AS claim_count,
    ROUND(SUM(w.claim_amount_usd)::NUMERIC, 2) AS total_claim_usd,
    ROUND(AVG(w.claim_amount_usd)::NUMERIC, 2) AS avg_claim_usd,
    SUM(CASE WHEN w.is_anomaly THEN 1 ELSE 0 END) AS anomaly_claim_count
FROM {{ ref('stg_warranty') }} w
GROUP BY w.component, w.dealer_id, w.claim_month
