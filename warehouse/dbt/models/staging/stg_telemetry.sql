{{
  config(
    materialized='incremental',
    unique_key='event_id'
  )
}}

SELECT
    event_id,
    vehicle_id,
    event_timestamp,
    DATE(event_timestamp) AS event_date,
    rpm,
    temperature,
    battery,
    vibration,
    is_anomaly,
    anomaly_score,
    abnormal_sensor,
    is_late_event,
    ingested_at
FROM {{ source('oltp', 'telemetry_events') }}
WHERE rpm BETWEEN 0 AND 9000
  AND temperature BETWEEN -40 AND 160
  AND battery BETWEEN 0 AND 20
  AND vibration BETWEEN 0 AND 10
{% if is_incremental() %}
  AND ingested_at > (SELECT COALESCE(MAX(ingested_at), '1970-01-01'::timestamptz) FROM {{ this }})
{% endif %}
