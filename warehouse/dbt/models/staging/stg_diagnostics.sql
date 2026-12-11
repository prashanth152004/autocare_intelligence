SELECT
    diagnostic_id,
    vehicle_id,
    event_timestamp,
    DATE(event_timestamp) AS diagnostic_date,
    UPPER(TRIM(code)) AS dtc_code,
    TRIM(component) AS component,
    severity,
    description
FROM {{ source('oltp', 'diagnostic_events') }}
WHERE diagnostic_id IS NOT NULL
