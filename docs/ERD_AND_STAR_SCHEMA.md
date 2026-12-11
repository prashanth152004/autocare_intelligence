# Entity Relationship Diagram (ERD) & Star Schema

## 1. Operational ERD (`oltp` Schema)

```mermaid
erDiagram
    VEHICLES ||--o{ TELEMETRY_EVENTS : emits
    VEHICLES ||--o{ DIAGNOSTIC_EVENTS : logs
    VEHICLES ||--o{ SERVICE_RECORDS : undergoes
    VEHICLES ||--o{ WARRANTY_CLAIMS : files
    VEHICLES ||--o{ SERVICE_CASES : triggers
    VEHICLES ||--o{ ML_PREDICTIONS : receives
    ALERTS ||--o{ ALERT_AUDIT_HISTORY : tracks

    VEHICLES {
        varchar vehicle_id PK
        varchar vin UK
        varchar model
        varchar variant
        varchar dealer_id
        varchar customer_id
        date manufacture_date
        int odometer_km
    }
    TELEMETRY_EVENTS {
        varchar event_id PK
        varchar vehicle_id FK
        timestamptz event_timestamp
        int rpm
        float temperature
        float battery
        float vibration
        boolean is_anomaly
    }
    DIAGNOSTIC_EVENTS {
        varchar diagnostic_id PK
        varchar vehicle_id FK
        varchar code
        varchar component
        varchar severity
    }
    SERVICE_RECORDS {
        varchar service_id PK
        varchar vehicle_id FK
        varchar dealer_id
        date visit_date
        varchar component
        float cost
        boolean repeat_visit
    }
    WARRANTY_CLAIMS {
        varchar claim_id PK
        varchar vehicle_id FK
        varchar dealer_id
        varchar component
        date claim_date
        float amount
        boolean is_anomaly
    }
    SPARE_PARTS {
        varchar part_id PK
        varchar dealer_id
        varchar component
        int stock
        int reorder_threshold
        int lead_time
    }
```

## 2. Analytical Star Schema (`dw` Schema)

```mermaid
erDiagram
    DIM_VEHICLE ||--o{ FACT_TELEMETRY : vehicle_sk
    DIM_DATE ||--o{ FACT_TELEMETRY : date_key

    DIM_VEHICLE ||--o{ FACT_SERVICE : vehicle_sk
    DIM_DEALER ||--o{ FACT_SERVICE : dealer_sk
    DIM_COMPONENT ||--o{ FACT_SERVICE : component_sk
    DIM_DATE ||--o{ FACT_SERVICE : date_key

    DIM_VEHICLE ||--o{ FACT_WARRANTY : vehicle_sk
    DIM_DEALER ||--o{ FACT_WARRANTY : dealer_sk
    DIM_COMPONENT ||--o{ FACT_WARRANTY : component_sk
    DIM_DATE ||--o{ FACT_WARRANTY : date_key

    DIM_DEALER ||--o{ FACT_PARTS : dealer_sk
    DIM_COMPONENT ||--o{ FACT_PARTS : component_sk
    DIM_DATE ||--o{ FACT_PARTS : date_key

    DIM_MODEL ||--o{ DIM_VEHICLE : model_sk
    DIM_DEALER ||--o{ DIM_VEHICLE : dealer_sk
    DIM_CUSTOMER ||--o{ DIM_VEHICLE : customer_sk
```

## Fact Table Grain & Double-Counting Prevention

- `fact_telemetry`: **1 row per validated vehicle telemetry reading event** (`event_id`).
- `fact_service`: **1 row per vehicle service visit** (`service_id`).
- `fact_warranty`: **1 row per warranty claim** (`claim_id`).
- `fact_parts`: **1 row per dealer × component inventory snapshot** (`part_id`).

**Avoiding Fan-Out / Double-Counting**: Never join two fact tables directly (e.g., `fact_service` directly to `fact_warranty` on `dealer_sk`), because an M:N join multiplies row counts and inflates cost sums. Instead, pre-aggregate each fact table in its own CTE at the shared dimension grain (`dealer_sk`, `vehicle_sk`, or `date_key`), then `LEFT JOIN` those aggregated CTEs to the conformed dimension table (see `warehouse/sql/04_analytical_queries.sql`).
