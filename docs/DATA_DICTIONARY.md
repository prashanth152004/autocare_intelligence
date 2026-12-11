# AutoCare Intelligence — Data Dictionary

## Operational Tables (`oltp`)

### `oltp.vehicles`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `vehicle_id` | VARCHAR(20) | PK | Unique synthetic vehicle identifier (`VEH-00001`..`VEH-05000`) |
| `vin` | VARCHAR(32) | UNIQUE, NOT NULL | Synthetic 17-char Vehicle Identification Number |
| `model_id` | VARCHAR(20) | NOT NULL | Reference to `dim_model.model_id` |
| `model` | VARCHAR(64) | NOT NULL | Vehicle model family (`Apex EV`, `Horizon SUV`, etc.) |
| `variant` | VARCHAR(64) | NOT NULL | Trim / powertrain variant |
| `powertrain` | VARCHAR(32) | NOT NULL | `Electric`, `Hybrid`, `Gasoline`, `Diesel` |
| `manufacture_date` | DATE | NOT NULL | Production date used to compute vehicle age |
| `dealer_id` | VARCHAR(20) | NOT NULL | Primary servicing dealer (`DLR-001`..`DLR-100`) |
| `customer_id` | VARCHAR(20) | NOT NULL | Masked customer account ID |
| `odometer_km` | INTEGER | NOT NULL | Current cumulative odometer reading (km) |
| `warranty_expiry_date` | DATE | NOT NULL | 4-year factory warranty expiration |
| `status` | VARCHAR(32) | NOT NULL | `Active`, `In Service` |

### `oltp.telemetry_events`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `event_id` | VARCHAR(32) | PK | Unique event key for deduplication |
| `vehicle_id` | VARCHAR(20) | FK (`vehicles`) | Source vehicle |
| `event_timestamp` | TIMESTAMPTZ | NOT NULL | UTC sensor reading timestamp |
| `rpm` | INTEGER | [0, 9000] | Motor / engine RPM |
| `temperature` | FLOAT | [-40, 160] | Thermal / coolant temperature (°C) |
| `battery` | FLOAT | [0, 20] | Auxiliary 12V / control bus voltage (V) |
| `vibration` | FLOAT | [0, 10] | Chassis / drivetrain RMS vibration (g) |
| `is_anomaly` | BOOLEAN | NOT NULL | Flagged by Isolation Forest / bounds detector |
| `anomaly_score` | FLOAT | [0, 1] | Normalized anomaly severity score |
| `is_late_event` | BOOLEAN | NOT NULL | True if event arrived behind per-vehicle watermark |

### `oltp.diagnostic_events`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `diagnostic_id` | VARCHAR(32) | PK | Unique diagnostic event ID |
| `vehicle_id` | VARCHAR(20) | FK (`vehicles`) | Vehicle reporting DTC |
| `code` | VARCHAR(16) | NOT NULL | Standard OBD-II / EV diagnostic trouble code |
| `component` | VARCHAR(64) | NOT NULL | Affected vehicle subsystem |
| `severity` | VARCHAR(16) | CHECK | `Low`, `Medium`, `High`, `Critical` |

### `oltp.service_records`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `service_id` | VARCHAR(32) | PK | Unique service visit ID |
| `vehicle_id` | VARCHAR(20) | FK (`vehicles`) | Serviced vehicle |
| `dealer_id` | VARCHAR(20) | NOT NULL | Servicing dealer hub |
| `visit_date` | DATE | NOT NULL | Date of service visit |
| `issue` | VARCHAR(255) | NOT NULL | Service description or failure repair |
| `cost` | FLOAT | >= 0 | Total repair invoice (USD) |
| `turnaround_hours` | FLOAT | >= 0 | Bay turnaround duration (hours) |
| `repeat_visit` | BOOLEAN | NOT NULL | Whether vehicle returned within 30 days |

### `oltp.warranty_claims`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `claim_id` | VARCHAR(32) | PK | Unique claim ID |
| `vehicle_id` | VARCHAR(20) | FK (`vehicles`) | Claimed vehicle |
| `dealer_id` | VARCHAR(20) | NOT NULL | Submitting dealer |
| `component` | VARCHAR(64) | NOT NULL | Failed component |
| `claim_date` | DATE | NOT NULL | Claim submission date |
| `amount` | FLOAT | >= 0 | Claim amount (USD) |
| `is_anomaly` | BOOLEAN | NOT NULL | Flagged by Model D |

### `oltp.spare_parts`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `part_id` | VARCHAR(20) | PK | Unique dealer-part SKU |
| `dealer_id` | VARCHAR(20) | NOT NULL | Stocking dealer |
| `component` | VARCHAR(64) | NOT NULL | Associated component |
| `stock` | INTEGER | >= 0 | Current units on hand |
| `reorder_threshold` | INTEGER | >= 0 | Minimum safety stock trigger |
| `estimated_monthly_demand` | INTEGER | >= 0 | Forecasted 30-day consumption |
| `lead_time` | INTEGER | >= 0 | Supplier replenishment lead time (days) |

### Governance & Intelligence Tables
- `oltp.users`: RBAC accounts (`admin`, `dealer_manager`, `service_engineer`, `analyst`), bcrypt hashes.
- `oltp.alerts` & `oltp.alert_audit_history`: Automated decision alerts with deduplication keys and immutable audit logs.
- `oltp.service_cases`: Auto-generated critical service cases (Rule 4).
- `oltp.ml_predictions`: Vehicle-level Model A failure probabilities, health scores, and contributing drivers.
- `oltp.dq_check_runs`: Persisted Data Quality assertion metrics.
- `oltp.pipeline_runs`: Airflow & batch execution history.
- `oltp.notification_logs`: Email / Slack / Teams notification delivery logs.
