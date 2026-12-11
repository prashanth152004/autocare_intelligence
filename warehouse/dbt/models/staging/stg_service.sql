SELECT
    service_id,
    vehicle_id,
    dealer_id,
    visit_date,
    DATE_TRUNC('month', visit_date)::DATE AS visit_month,
    issue,
    TRIM(component) AS component,
    cost AS cost_usd,
    turnaround_hours,
    repeat_visit
FROM {{ source('oltp', 'service_records') }}
WHERE cost >= 0
