# AutoCare Intelligence — System Architecture

## End-to-End Architecture Diagram

```mermaid
flowchart LR
    subgraph Sources["Connected Fleet & Enterprise Sources"]
        V["Vehicle Telemetry Sensors (RPM, Temp, Battery, Vib)"]
        D["OBD-II / DTC Diagnostics"]
        ERP["Dealer DMS (Service, Parts, Warranty)"]
    end

    subgraph Streaming["Real-Time Ingestion & Lakehouse"]
        K["Apache Kafka (KRaft)\nvehicle-telemetry | vehicle-diagnostics | vehicle-alerts"]
        DLQ["Dead Letter Queue\nvehicle-telemetry-dlq"]
        SP["Stream Processor & PySpark\nDedup | Watermark | Bounds"]
        BR["Bronze Data Lake\nMinIO / Date-Partitioned JSONL"]
        SV["Silver Layer\nCleansed & Validated"]
    end

    subgraph Warehouse["Analytical Warehouse & Transformations"]
        PG["PostgreSQL Warehouse\noltp.* + dw.* Star Schema"]
        DBT["dbt Core Models\nstaging -> intermediate -> marts"]
        DQ["Data Quality Engine\n16 Automated Assertions"]
        AF["Apache Airflow\n11 Orchestrated DAGs"]
    end

    subgraph Intelligence["ML & Decision Engine"]
        MLA["Model A: Failure Risk (XGBoost/HGBC)"]
        MLB["Model B: Sensor Anomaly (Isolation Forest)"]
        MLC["Model C: Demand Forecast (Time-Series GBR)"]
        MLD["Model D: Warranty Anomaly (Z-Score + IForest)"]
        DE["Decision Engine (Rules 1-4)\nAlert Dedup + Audit Trail"]
        NOTIF["Notifications\nSMTP Email | Slack | MS Teams"]
    end

    subgraph App["Application & Presentation"]
        API["FastAPI Backend\nJWT + RBAC + SSE/WS + OpenAPI"]
        UI["Next.js 14 Enterprise Dashboard\n17 Modules + Recharts + Tailwind"]
    end

    V --> K
    D --> K
    ERP --> BR
    K --> SP
    SP -->|Invalid / Orphan| DLQ
    SP --> BR
    BR --> SV
    SV --> PG
    PG --> DBT
    AF --> SP
    AF --> DBT
    AF --> DQ
    PG --> MLA & MLB & MLC & MLD
    MLA & MLB & MLD --> DE
    DE --> PG
    DE --> NOTIF
    PG --> API
    MLC --> API
    SP -->|Live SSE / WS| API
    API --> UI
```

## Layer Responsibilities & Technology Rationale

| Layer | Technology | Why Selected |
|---|---|---|
| **Ingestion & Streaming** | Apache Kafka (KRaft), `kafka-python-ng` | Decouples high-frequency telemetry producers from downstream storage/ML; KRaft eliminates ZooKeeper operational complexity; enables partition ordering, replay, and DLQ routing. |
| **Lakehouse (Bronze/Silver)** | MinIO + Date-Partitioned JSONL + PySpark | Bronze preserves immutable raw payloads for auditability & replay; PySpark handles scalable window deduplication and schema enforcement into Silver. |
| **Analytical Warehouse** | PostgreSQL 16 (`oltp` + `dw` Star Schema) | Strong ACID guarantees for operational alerts/service cases combined with indexed dimensional star schema (`dw.fact_*`, `dw.dim_*`) for BI & SQL analytics. |
| **Transformations & Quality** | dbt Core (`dbt-postgres`) + Python DQ Suite | Modular SQL DAG (`staging` → `intermediate` → `marts`), incremental telemetry processing, built-in `not_null`/`unique`/`relationships` tests, plus runtime observability metrics. |
| **Orchestration** | Apache Airflow | Industry-standard DAG dependency graph, cron scheduling, automatic retries, failure callbacks, and execution history tracking. |
| **Machine Learning** | Scikit-learn, XGBoost, Joblib | Reproducible tabular & time-series models with deterministic train/val/test evaluation and serialized `.joblib` scoring artifacts. |
| **Backend API** | FastAPI + Pydantic v2 + SQLAlchemy 2.0 + PyJWT | High-performance async REST/SSE/WebSocket server, automatic OpenAPI docs, strict schema validation, bcrypt + JWT RBAC security. |
| **Frontend UI** | Next.js 14 (App Router), TypeScript, Tailwind, Recharts | Server/client hybrid enterprise SaaS UX with responsive dark-navy aesthetic and interactive analytics across all 17 operational modules. |
