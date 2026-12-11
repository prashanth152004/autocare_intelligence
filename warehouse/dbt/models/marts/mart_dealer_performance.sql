WITH wrn_dealer AS (
    SELECT
        dealer_id,
        COUNT(*) AS warranty_claims,
        ROUND(SUM(claim_amount_usd)::NUMERIC, 2) AS total_warranty_usd
    FROM {{ ref('stg_warranty') }}
    GROUP BY dealer_id
)
SELECT
    d.dealer_id,
    d.dealer_name,
    d.region,
    d.city,
    d.tier,
    d.rating,
    COALESCE(s.total_services, 0) AS total_services,
    COALESCE(s.total_service_revenue_usd, 0) AS total_service_revenue_usd,
    COALESCE(s.avg_service_cost_usd, 0) AS avg_service_cost_usd,
    COALESCE(s.avg_turnaround_hours, 0) AS avg_turnaround_hours,
    COALESCE(s.repeat_rate_pct, 0) AS repeat_rate_pct,
    COALESCE(w.warranty_claims, 0) AS warranty_claims,
    COALESCE(w.total_warranty_usd, 0) AS total_warranty_usd,
    RANK() OVER (ORDER BY d.rating DESC, COALESCE(s.repeat_rate_pct, 0) ASC) AS performance_rank
FROM {{ source('dw', 'dim_dealer') }} d
LEFT JOIN {{ ref('int_dealer_service') }} s ON d.dealer_id = s.dealer_id
LEFT JOIN wrn_dealer w ON d.dealer_id = w.dealer_id
