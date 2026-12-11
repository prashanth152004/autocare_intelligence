"""
AutoCare Intelligence — Bronze & Silver Lakehouse + Warehouse Loader.

Bronze Layer:
  - Immutable append-only raw event storage partitioned by ingestion date.
  - Optional MinIO object-storage upload with local filesystem mirror.
Silver Layer:
  - Schema validation, null handling, business-key deduplication,
    UTC timestamp standardization, sensor bounds validation, audit columns.
Warehouse Layer:
  - Idempotent load into OLTP tables and Star Schema (dw.dim_*, dw.fact_*).
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.database import IS_SQLITE, SessionLocal, engine, init_db
from backend.app.models import (
    DiagnosticEvent,
    DimComponent,
    DimCustomer,
    DimDate,
    DimDealer,
    DimModel,
    DimVehicle,
    FactParts,
    FactService,
    FactTelemetry,
    FactWarranty,
    PipelineRun,
    ServiceCase,
    ServiceRecord,
    SparePart,
    TelemetryEvent,
    Vehicle,
    WarrantyClaim,
)

logger = logging.getLogger("autocare.lakehouse")

SENSOR_BOUNDS = {
    "rpm": (0, 9000),
    "temperature": (-40.0, 160.0),
    "battery": (0.0, 20.0),
    "vibration": (0.0, 10.0),
}


def _try_upload_minio(local_file: Path, object_name: str) -> bool:
    settings = get_settings()
    try:
        import urllib3
        from minio import Minio

        endpoint = settings.MINIO_ENDPOINT.replace("http://", "").replace("https://", "")
        secure = settings.MINIO_ENDPOINT.startswith("https://")
        http_client = urllib3.PoolManager(timeout=0.5, retries=False)
        client = Minio(
            endpoint,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=secure,
            http_client=http_client,
        )
        if not client.bucket_exists(settings.MINIO_BUCKET_BRONZE):
            client.make_bucket(settings.MINIO_BUCKET_BRONZE)
        client.fput_object(settings.MINIO_BUCKET_BRONZE, object_name, str(local_file))
        return True
    except Exception as exc:
        logger.debug("MinIO unavailable (%s); persisted locally at %s", exc, local_file)
        return False


def append_to_bronze(dataset_name: str, records: List[Dict[str, Any]], source: str = "batch") -> Path:
    """Append raw records to immutable date-partitioned JSONL files in Bronze layer."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    ingest_date = now.strftime("%Y-%m-%d")
    batch_id = uuid.uuid4().hex[:12]

    bronze_dir = Path(settings.LOCAL_LAKE_PATH) / "bronze" / dataset_name / f"ingest_date={ingest_date}"
    bronze_dir.mkdir(parents=True, exist_ok=True)
    out_file = bronze_dir / f"part-{now.strftime('%H%M%S')}-{batch_id}.jsonl"

    with out_file.open("w", encoding="utf-8") as fh:
        for rec in records:
            envelope = {
                "_ingestion_ts": now.isoformat(),
                "_source": source,
                "_batch_id": batch_id,
                **rec,
            }
            fh.write(json.dumps(envelope, default=str) + "\n")

    _try_upload_minio(out_file, f"{dataset_name}/ingest_date={ingest_date}/{out_file.name}")
    return out_file


def cleanse_telemetry_df(df: pd.DataFrame, valid_vehicles: set[str] | None = None) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Silver-layer cleansing for telemetry:
    - Required non-null checks
    - Business key deduplication on event_id
    - UTC timestamp standardization
    - Sensor range validation
    - Referential integrity check (if valid_vehicles provided)
    Returns (clean_df, rejected_df).
    """
    if df.empty:
        return df.copy(), df.copy()

    work = df.copy()
    work["_reject_reason"] = ""

    required_cols = ["event_id", "vehicle_id", "timestamp", "rpm", "temperature", "battery", "vibration"]
    for col in required_cols:
        if col not in work.columns:
            work[col] = None
        null_mask = work[col].isna() | (work[col].astype(str).str.strip() == "")
        work.loc[null_mask, "_reject_reason"] += f"null:{col};"

    # Parse and standardize timestamp
    parsed_ts = pd.to_datetime(work["timestamp"], utc=True, errors="coerce")
    bad_ts = parsed_ts.isna()
    work.loc[bad_ts, "_reject_reason"] += "invalid_timestamp;"
    work["timestamp"] = parsed_ts

    # Numeric coercion & sensor bounds
    for sensor, (low, high) in SENSOR_BOUNDS.items():
        vals = pd.to_numeric(work[sensor], errors="coerce")
        invalid_mask = vals.isna() | (vals < low) | (vals > high)
        work.loc[invalid_mask, "_reject_reason"] += f"out_of_bounds:{sensor};"
        work[sensor] = vals

    if valid_vehicles is not None:
        orphan_mask = ~work["vehicle_id"].astype(str).isin(valid_vehicles)
        work.loc[orphan_mask, "_reject_reason"] += "missing_vehicle_fk;"

    # Deduplicate by event_id keeping earliest/first valid
    dup_mask = work.duplicated(subset=["event_id"], keep="first")
    work.loc[dup_mask, "_reject_reason"] += "duplicate_event_id;"

    rejected = work[work["_reject_reason"] != ""].copy()
    clean = work[work["_reject_reason"] == ""].drop(columns=["_reject_reason"]).copy()
    clean["rpm"] = clean["rpm"].astype(int)
    clean["_silver_processed_at"] = datetime.now(timezone.utc).isoformat()
    clean["_dq_status"] = "PASSED"
    return clean, rejected


def cleanse_generic_df(
    df: pd.DataFrame,
    pk_col: str,
    required_cols: List[str],
    numeric_positive_cols: List[str] | None = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Generic Silver-layer cleansing with null, duplicate, and positive numeric checks."""
    if df.empty:
        return df.copy(), df.copy()
    work = df.copy()
    work["_reject_reason"] = ""
    for col in required_cols:
        null_mask = work[col].isna() | (work[col].astype(str).str.strip() == "")
        work.loc[null_mask, "_reject_reason"] += f"null:{col};"
    if numeric_positive_cols:
        for col in numeric_positive_cols:
            vals = pd.to_numeric(work[col], errors="coerce")
            bad = vals.isna() | (vals < 0)
            work.loc[bad, "_reject_reason"] += f"negative_or_nan:{col};"
            work[col] = vals
    dup_mask = work.duplicated(subset=[pk_col], keep="first")
    work.loc[dup_mask, "_reject_reason"] += f"duplicate:{pk_col};"
    rejected = work[work["_reject_reason"] != ""].copy()
    clean = work[work["_reject_reason"] == ""].drop(columns=["_reject_reason"]).copy()
    clean["_silver_processed_at"] = datetime.now(timezone.utc).isoformat()
    return clean, rejected


def _write_silver_csv(dataset_name: str, clean_df: pd.DataFrame, rejected_df: pd.DataFrame) -> None:
    settings = get_settings()
    silver_dir = Path(settings.LOCAL_LAKE_PATH) / "silver" / dataset_name
    silver_dir.mkdir(parents=True, exist_ok=True)
    clean_df.to_csv(silver_dir / f"{dataset_name}_clean.csv", index=False)
    if not rejected_df.empty:
        dlq_dir = Path(settings.LOCAL_LAKE_PATH) / "bronze" / "dlq"
        dlq_dir.mkdir(parents=True, exist_ok=True)
        rejected_df.to_csv(dlq_dir / f"{dataset_name}_rejected.csv", index=False)


def _bulk_insert_ignore(db: Session, model_cls, rows: List[Dict[str, Any]], pk_field: str) -> int:
    """Insert rows idempotently by checking existing primary keys."""
    if not rows:
        return 0
    existing_pks = {r[0] for r in db.query(getattr(model_cls, pk_field)).all()}
    to_insert = [r for r in rows if r[pk_field] not in existing_pks]
    if not to_insert:
        return 0
    # Chunk inserts for SQLite/PostgreSQL parameter limits
    chunk_size = 1000
    for i in range(0, len(to_insert), chunk_size):
        db.bulk_insert_mappings(model_cls, to_insert[i : i + chunk_size])
    db.commit()
    return len(to_insert)


def run_seed_to_lake_and_warehouse(seeds_dir: Path | None = None) -> Dict[str, Any]:
    """
    Full Bronze -> Silver -> OLTP -> Star Schema Warehouse load from seed CSVs.
    Idempotent: safe to run multiple times without duplicating rows.
    """
    settings = get_settings()
    seeds_path = seeds_dir or (Path(settings.LOCAL_LAKE_PATH) / "seeds")
    init_db()

    started = datetime.now(timezone.utc)
    db = SessionLocal()
    summary: Dict[str, Any] = {"bronze_files": [], "silver_counts": {}, "loaded_oltp": {}, "loaded_dw": {}}

    try:
        # Read raw CSVs
        models_df = pd.read_csv(seeds_path / "vehicle_models.csv")
        comp_df = pd.read_csv(seeds_path / "components.csv")
        date_df = pd.read_csv(seeds_path / "dim_date.csv")
        dealers_df = pd.read_csv(seeds_path / "dealers.csv")
        customers_df = pd.read_csv(seeds_path / "customers.csv")
        vehicles_df = pd.read_csv(seeds_path / "vehicles.csv")
        telemetry_df = pd.read_csv(seeds_path / "telemetry.csv")
        diag_df = pd.read_csv(seeds_path / "diagnostics.csv")
        service_df = pd.read_csv(seeds_path / "service.csv")
        warranty_df = pd.read_csv(seeds_path / "warranty.csv")
        parts_df = pd.read_csv(seeds_path / "parts.csv")
        cases_df = pd.read_csv(seeds_path / "service_cases.csv")

        # 1. Bronze ingestion (sample/full raw JSONL snapshots)
        for name, df in [
            ("vehicles", vehicles_df),
            ("telemetry", telemetry_df),
            ("diagnostics", diag_df),
            ("service", service_df),
            ("warranty", warranty_df),
            ("parts", parts_df),
        ]:
            b_file = append_to_bronze(name, df.to_dict(orient="records"), source="seed_ingestion")
            summary["bronze_files"].append(str(b_file))

        # 2. Silver cleansing
        veh_clean, veh_rej = cleanse_generic_df(vehicles_df, "vehicle_id", ["vehicle_id", "vin", "model", "dealer_id"])
        _write_silver_csv("vehicles", veh_clean, veh_rej)
        valid_vehicles = set(veh_clean["vehicle_id"].astype(str))

        tel_clean, tel_rej = cleanse_telemetry_df(telemetry_df, valid_vehicles=valid_vehicles)
        _write_silver_csv("telemetry", tel_clean, tel_rej)

        diag_clean, diag_rej = cleanse_generic_df(diag_df, "diagnostic_id", ["diagnostic_id", "vehicle_id", "code", "component", "severity"])
        _write_silver_csv("diagnostics", diag_clean, diag_rej)

        srv_clean, srv_rej = cleanse_generic_df(service_df, "service_id", ["service_id", "vehicle_id", "dealer_id", "visit_date"], ["cost", "turnaround_hours"])
        _write_silver_csv("service", srv_clean, srv_rej)

        wrn_clean, wrn_rej = cleanse_generic_df(warranty_df, "claim_id", ["claim_id", "vehicle_id", "component", "claim_date"], ["amount"])
        _write_silver_csv("warranty", wrn_clean, wrn_rej)

        prt_clean, prt_rej = cleanse_generic_df(parts_df, "part_id", ["part_id", "dealer_id", "component"], ["stock", "lead_time"])
        _write_silver_csv("parts", prt_clean, prt_rej)

        summary["silver_counts"] = {
            "vehicles": len(veh_clean),
            "telemetry": len(tel_clean),
            "diagnostics": len(diag_clean),
            "service": len(srv_clean),
            "warranty": len(wrn_clean),
            "parts": len(prt_clean),
        }

        # 3. Load OLTP Tables
        veh_records = []
        for r in veh_clean.to_dict(orient="records"):
            veh_records.append(
                {
                    "vehicle_id": r["vehicle_id"],
                    "vin": r["vin"],
                    "model_id": r["model_id"],
                    "model": r["model"],
                    "variant": r["variant"],
                    "powertrain": r["powertrain"],
                    "manufacture_date": date.fromisoformat(str(r["manufacture_date"])[:10]),
                    "dealer_id": r["dealer_id"],
                    "customer_id": r["customer_id"],
                    "odometer_km": int(r["odometer_km"]),
                    "warranty_expiry_date": date.fromisoformat(str(r["warranty_expiry_date"])[:10]),
                    "status": r["status"],
                }
            )
        summary["loaded_oltp"]["vehicles"] = _bulk_insert_ignore(db, Vehicle, veh_records, "vehicle_id")

        tel_records = []
        for r in tel_clean.to_dict(orient="records"):
            ts = pd.Timestamp(r["timestamp"]).to_pydatetime()
            temp = float(r["temperature"])
            vib = float(r["vibration"])
            bat = float(r["battery"])
            rpm = int(r["rpm"])
            is_anom = temp > 99.0 or vib > 0.60 or bat < 11.9 or rpm > 4500
            abn_sensor = (
                "temperature"
                if temp > 99.0
                else ("vibration" if vib > 0.60 else ("battery" if bat < 11.9 else ("rpm" if rpm > 4500 else None)))
            )
            tel_records.append(
                {
                    "event_id": r["event_id"],
                    "vehicle_id": r["vehicle_id"],
                    "event_timestamp": ts,
                    "rpm": rpm,
                    "temperature": temp,
                    "battery": bat,
                    "vibration": vib,
                    "is_anomaly": is_anom,
                    "anomaly_score": round(min(1.0, max(0.0, (temp - 80) / 45.0 + vib * 0.4)), 4) if is_anom else 0.05,
                    "abnormal_sensor": abn_sensor,
                    "ingestion_source": "silver_batch",
                    "is_late_event": False,
                }
            )
        summary["loaded_oltp"]["telemetry_events"] = _bulk_insert_ignore(db, TelemetryEvent, tel_records, "event_id")

        diag_records = [
            {
                "diagnostic_id": r["diagnostic_id"],
                "vehicle_id": r["vehicle_id"],
                "event_timestamp": pd.Timestamp(r["timestamp"]).to_pydatetime(),
                "code": r["code"],
                "component": r["component"],
                "severity": r["severity"],
                "description": r.get("description", ""),
            }
            for r in diag_clean.to_dict(orient="records")
        ]
        summary["loaded_oltp"]["diagnostic_events"] = _bulk_insert_ignore(db, DiagnosticEvent, diag_records, "diagnostic_id")

        srv_records = [
            {
                "service_id": r["service_id"],
                "vehicle_id": r["vehicle_id"],
                "dealer_id": r["dealer_id"],
                "visit_date": date.fromisoformat(str(r["visit_date"])[:10]),
                "issue": r["issue"],
                "component": r["component"],
                "cost": float(r["cost"]),
                "turnaround_hours": float(r["turnaround_hours"]),
                "repeat_visit": bool(r["repeat_visit"]),
            }
            for r in srv_clean.to_dict(orient="records")
        ]
        summary["loaded_oltp"]["service_records"] = _bulk_insert_ignore(db, ServiceRecord, srv_records, "service_id")

        wrn_records = [
            {
                "claim_id": r["claim_id"],
                "vehicle_id": r["vehicle_id"],
                "dealer_id": r["dealer_id"],
                "component": r["component"],
                "claim_date": date.fromisoformat(str(r["claim_date"])[:10]),
                "amount": float(r["amount"]),
                "status": r["status"],
                "is_anomaly": float(r["amount"]) > 3500.0,
                "anomaly_reason": "High claim amount (> $3,500)" if float(r["amount"]) > 3500.0 else None,
            }
            for r in wrn_clean.to_dict(orient="records")
        ]
        summary["loaded_oltp"]["warranty_claims"] = _bulk_insert_ignore(db, WarrantyClaim, wrn_records, "claim_id")

        prt_records = [
            {
                "part_id": r["part_id"],
                "part_name": r["part_name"],
                "component_id": r["component_id"],
                "component": r["component"],
                "dealer_id": r["dealer_id"],
                "stock": int(r["stock"]),
                "reorder_threshold": int(r["reorder_threshold"]),
                "estimated_monthly_demand": int(r["estimated_monthly_demand"]),
                "lead_time": int(r["lead_time"]),
                "unit_cost_usd": float(r["unit_cost_usd"]),
            }
            for r in prt_clean.to_dict(orient="records")
        ]
        summary["loaded_oltp"]["spare_parts"] = _bulk_insert_ignore(db, SparePart, prt_records, "part_id")

        case_records = [
            {
                "case_id": r["case_id"],
                "vehicle_id": r["vehicle_id"],
                "dealer_id": r["dealer_id"],
                "diagnostic_code": r["diagnostic_code"],
                "component": r["component"],
                "priority": r["priority"],
                "status": r["status"],
                "recommended_action": r["recommended_action"],
                "created_at": pd.Timestamp(r["created_at"]).to_pydatetime(),
            }
            for r in cases_df.to_dict(orient="records")
        ]
        summary["loaded_oltp"]["service_cases"] = _bulk_insert_ignore(db, ServiceCase, case_records, "case_id")

        # 4. Load Star Schema Dimensions
        summary["loaded_dw"]["dim_model"] = _bulk_insert_ignore(db, DimModel, models_df.to_dict(orient="records"), "model_id")
        summary["loaded_dw"]["dim_dealer"] = _bulk_insert_ignore(db, DimDealer, dealers_df.to_dict(orient="records"), "dealer_id")
        summary["loaded_dw"]["dim_customer"] = _bulk_insert_ignore(db, DimCustomer, customers_df.to_dict(orient="records"), "customer_id")
        comp_dim_rows = comp_df[["component_id", "component_name", "system_category", "unit_cost_usd", "base_lead_time_days"]].to_dict(orient="records")
        summary["loaded_dw"]["dim_component"] = _bulk_insert_ignore(db, DimComponent, comp_dim_rows, "component_id")

        date_rows = [
            {
                **r,
                "full_date": date.fromisoformat(str(r["full_date"])[:10]),
                "is_weekend": bool(r["is_weekend"]),
            }
            for r in date_df.to_dict(orient="records")
        ]
        summary["loaded_dw"]["dim_date"] = _bulk_insert_ignore(db, DimDate, date_rows, "date_key")

        # Lookup surrogate keys for dim_vehicle and facts
        model_sk_map = dict(db.query(DimModel.model_id, DimModel.model_sk).all())
        dealer_sk_map = dict(db.query(DimDealer.dealer_id, DimDealer.dealer_sk).all())
        cust_sk_map = dict(db.query(DimCustomer.customer_id, DimCustomer.customer_sk).all())
        comp_sk_map = dict(db.query(DimComponent.component_name, DimComponent.component_sk).all())

        dim_veh_rows = []
        for r in veh_records:
            dim_veh_rows.append(
                {
                    "vehicle_id": r["vehicle_id"],
                    "vin": r["vin"],
                    "model_sk": model_sk_map[r["model_id"]],
                    "dealer_sk": dealer_sk_map[r["dealer_id"]],
                    "customer_sk": cust_sk_map[r["customer_id"]],
                    "manufacture_date": r["manufacture_date"],
                    "warranty_expiry_date": r["warranty_expiry_date"],
                    "odometer_km": r["odometer_km"],
                    "status": r["status"],
                }
            )
        summary["loaded_dw"]["dim_vehicle"] = _bulk_insert_ignore(db, DimVehicle, dim_veh_rows, "vehicle_id")
        veh_sk_map = dict(db.query(DimVehicle.vehicle_id, DimVehicle.vehicle_sk).all())
        valid_date_keys = {r[0] for r in db.query(DimDate.date_key).all()}
        default_date_key = max(valid_date_keys) if valid_date_keys else 20261201

        def to_date_key(d_val: date | datetime) -> int:
            k = int(d_val.strftime("%Y%m%d"))
            return k if k in valid_date_keys else default_date_key

        # Fact Tables
        fact_tel_rows = [
            {
                "event_id": r["event_id"],
                "vehicle_sk": veh_sk_map[r["vehicle_id"]],
                "date_key": to_date_key(r["event_timestamp"]),
                "event_timestamp": r["event_timestamp"],
                "rpm": r["rpm"],
                "temperature": r["temperature"],
                "battery": r["battery"],
                "vibration": r["vibration"],
                "is_anomaly": r["is_anomaly"],
                "anomaly_score": r["anomaly_score"],
            }
            for r in tel_records
            if r["vehicle_id"] in veh_sk_map
        ]
        summary["loaded_dw"]["fact_telemetry"] = _bulk_insert_ignore(db, FactTelemetry, fact_tel_rows, "event_id")

        fact_srv_rows = [
            {
                "service_id": r["service_id"],
                "vehicle_sk": veh_sk_map[r["vehicle_id"]],
                "dealer_sk": dealer_sk_map[r["dealer_id"]],
                "component_sk": comp_sk_map.get(r["component"], next(iter(comp_sk_map.values()))),
                "date_key": to_date_key(r["visit_date"]),
                "cost_usd": r["cost"],
                "turnaround_hours": r["turnaround_hours"],
                "repeat_visit_flag": 1 if r["repeat_visit"] else 0,
            }
            for r in srv_records
            if r["vehicle_id"] in veh_sk_map and r["dealer_id"] in dealer_sk_map
        ]
        summary["loaded_dw"]["fact_service"] = _bulk_insert_ignore(db, FactService, fact_srv_rows, "service_id")

        fact_wrn_rows = [
            {
                "claim_id": r["claim_id"],
                "vehicle_sk": veh_sk_map[r["vehicle_id"]],
                "dealer_sk": dealer_sk_map[r["dealer_id"]],
                "component_sk": comp_sk_map.get(r["component"], next(iter(comp_sk_map.values()))),
                "date_key": to_date_key(r["claim_date"]),
                "claim_amount_usd": r["amount"],
                "claim_status": r["status"],
                "is_anomaly": r["is_anomaly"],
            }
            for r in wrn_records
            if r["vehicle_id"] in veh_sk_map and r["dealer_id"] in dealer_sk_map
        ]
        summary["loaded_dw"]["fact_warranty"] = _bulk_insert_ignore(db, FactWarranty, fact_wrn_rows, "claim_id")

        fact_prt_rows = [
            {
                "part_id": r["part_id"],
                "dealer_sk": dealer_sk_map[r["dealer_id"]],
                "component_sk": comp_sk_map.get(r["component"], next(iter(comp_sk_map.values()))),
                "date_key": default_date_key,
                "stock_on_hand": r["stock"],
                "reorder_threshold": r["reorder_threshold"],
                "estimated_monthly_demand": r["estimated_monthly_demand"],
                "lead_time_days": r["lead_time"],
                "unit_cost_usd": r["unit_cost_usd"],
                "shortage_gap": max(0, r["reorder_threshold"] - r["stock"]),
            }
            for r in prt_records
            if r["dealer_id"] in dealer_sk_map
        ]
        summary["loaded_dw"]["fact_parts"] = _bulk_insert_ignore(db, FactParts, fact_prt_rows, "part_id")

        finished = datetime.now(timezone.utc)
        total_loaded = sum(summary["loaded_oltp"].values())
        db.add(
            PipelineRun(
                dag_id="seed_bronze_silver_warehouse",
                run_id=f"run_{started.strftime('%Y%m%d_%H%M%S')}",
                status="SUCCESS",
                records_processed=total_loaded,
                duration_seconds=round((finished - started).total_seconds(), 2),
                started_at=started,
                finished_at=finished,
            )
        )
        db.commit()
        logger.info("Lakehouse & warehouse ingestion completed: %s", summary["loaded_oltp"])
        return summary
    except Exception as exc:
        db.rollback()
        logger.exception("Lakehouse load failed: %s", exc)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    res = run_seed_to_lake_and_warehouse()
    print(json.dumps(res, indent=2))
