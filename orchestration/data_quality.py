"""
AutoCare Intelligence — Automated Data Quality & Observability Suite.

Executes checks across persisted operational & warehouse tables:
1. Null values
2. Duplicate records & unique identifiers
3. Referential integrity (foreign keys to vehicles)
4. Valid sensor bounds (RPM, temperature, battery, vibration)
5. Timestamp validity & data freshness
6. Business-rule violations (non-negative costs, stock, claim amounts)
7. Data-volume anomaly check
8. Pipeline execution health
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal, init_db
from backend.app.models import (
    DQCheckRun,
    DiagnosticEvent,
    PipelineRun,
    ServiceRecord,
    SparePart,
    TelemetryEvent,
    Vehicle,
    WarrantyClaim,
)

logger = logging.getLogger("autocare.data_quality")


def run_data_quality_suite(db: Session | None = None) -> Dict[str, Any]:
    """Run all automated DQ checks and persist results to `dq_check_runs`."""
    own_db = db is None
    session = db or SessionLocal()
    run_id = f"DQ-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
    results: List[Dict[str, Any]] = []

    try:
        total_veh = session.query(func.count(Vehicle.vehicle_id)).scalar() or 0
        total_tel = session.query(func.count(TelemetryEvent.event_id)).scalar() or 0
        total_diag = session.query(func.count(DiagnosticEvent.diagnostic_id)).scalar() or 0
        total_srv = session.query(func.count(ServiceRecord.service_id)).scalar() or 0
        total_wrn = session.query(func.count(WarrantyClaim.claim_id)).scalar() or 0
        total_prt = session.query(func.count(SparePart.part_id)).scalar() or 0

        def record_check(dataset: str, name: str, checked: int, failed: int, details: str = "") -> None:
            passed = max(0, checked - failed)
            status = "PASS" if failed == 0 else ("WARN" if failed <= 5 else "FAIL")
            row = DQCheckRun(
                run_id=run_id,
                dataset_name=dataset,
                check_name=name,
                records_checked=checked,
                passed_count=passed,
                failed_count=failed,
                status=status,
                details=details,
            )
            session.add(row)
            results.append(
                {
                    "dataset": dataset,
                    "check_name": name,
                    "records_checked": checked,
                    "passed_count": passed,
                    "failed_count": failed,
                    "status": status,
                    "details": details,
                }
            )

        # 1. Null & unique ID checks
        null_veh = session.query(func.count(Vehicle.vehicle_id)).filter(
            (Vehicle.vin.is_(None)) | (Vehicle.model.is_(None)) | (Vehicle.dealer_id.is_(None))
        ).scalar() or 0
        record_check("vehicles", "Non-null VIN, model, dealer_id", total_veh, null_veh)

        dup_vins = (
            session.query(Vehicle.vin)
            .group_by(Vehicle.vin)
            .having(func.count(Vehicle.vehicle_id) > 1)
            .count()
        )
        record_check("vehicles", "Unique VIN identifier", total_veh, dup_vins)

        # 2. Sensor bounds checks
        bad_rpm = session.query(func.count(TelemetryEvent.event_id)).filter(
            (TelemetryEvent.rpm < 0) | (TelemetryEvent.rpm > 9000)
        ).scalar() or 0
        record_check("telemetry_events", "Valid RPM range [0, 9000]", total_tel, bad_rpm)

        bad_temp = session.query(func.count(TelemetryEvent.event_id)).filter(
            (TelemetryEvent.temperature < -40.0) | (TelemetryEvent.temperature > 160.0)
        ).scalar() or 0
        record_check("telemetry_events", "Valid temperature range [-40, 160 C]", total_tel, bad_temp)

        bad_bat = session.query(func.count(TelemetryEvent.event_id)).filter(
            (TelemetryEvent.battery < 0.0) | (TelemetryEvent.battery > 20.0)
        ).scalar() or 0
        record_check("telemetry_events", "Valid battery voltage range [0, 20 V]", total_tel, bad_bat)

        bad_vib = session.query(func.count(TelemetryEvent.event_id)).filter(
            (TelemetryEvent.vibration < 0.0) | (TelemetryEvent.vibration > 10.0)
        ).scalar() or 0
        record_check("telemetry_events", "Valid vibration range [0, 10 g]", total_tel, bad_vib)

        # 3. Referential integrity checks (orphan vehicle references)
        veh_subq = session.query(Vehicle.vehicle_id)
        orphan_tel = session.query(func.count(TelemetryEvent.event_id)).filter(
            ~TelemetryEvent.vehicle_id.in_(veh_subq)
        ).scalar() or 0
        record_check("telemetry_events", "Referential integrity (vehicle_id -> vehicles)", total_tel, orphan_tel)

        orphan_diag = session.query(func.count(DiagnosticEvent.diagnostic_id)).filter(
            ~DiagnosticEvent.vehicle_id.in_(veh_subq)
        ).scalar() or 0
        record_check("diagnostic_events", "Referential integrity (vehicle_id -> vehicles)", total_diag, orphan_diag)

        orphan_srv = session.query(func.count(ServiceRecord.service_id)).filter(
            ~ServiceRecord.vehicle_id.in_(veh_subq)
        ).scalar() or 0
        record_check("service_records", "Referential integrity (vehicle_id -> vehicles)", total_srv, orphan_srv)

        orphan_wrn = session.query(func.count(WarrantyClaim.claim_id)).filter(
            ~WarrantyClaim.vehicle_id.in_(veh_subq)
        ).scalar() or 0
        record_check("warranty_claims", "Referential integrity (vehicle_id -> vehicles)", total_wrn, orphan_wrn)

        # 4. Business rule & invalid timestamp checks
        neg_srv_cost = session.query(func.count(ServiceRecord.service_id)).filter(
            (ServiceRecord.cost < 0) | (ServiceRecord.turnaround_hours < 0)
        ).scalar() or 0
        record_check("service_records", "Business rule: non-negative cost & turnaround", total_srv, neg_srv_cost)

        neg_wrn_amt = session.query(func.count(WarrantyClaim.claim_id)).filter(
            WarrantyClaim.amount < 0
        ).scalar() or 0
        record_check("warranty_claims", "Business rule: non-negative claim amount", total_wrn, neg_wrn_amt)

        neg_stock = session.query(func.count(SparePart.part_id)).filter(
            (SparePart.stock < 0) | (SparePart.lead_time < 0)
        ).scalar() or 0
        record_check("spare_parts", "Business rule: non-negative stock & lead time", total_prt, neg_stock)

        # 5. Timestamp validity & data freshness
        future_limit = datetime.now(timezone.utc) + timedelta(days=1)
        future_tel = session.query(func.count(TelemetryEvent.event_id)).filter(
            TelemetryEvent.event_timestamp > future_limit
        ).scalar() or 0
        record_check("telemetry_events", "Timestamp validity (no far-future timestamps)", total_tel, future_tel)

        # 6. Data-volume anomaly check (ensure non-empty critical tables)
        vol_failures = 0 if (total_veh >= 10 and total_tel >= 10 and total_srv >= 5) else 1
        record_check(
            "warehouse",
            "Data-volume baseline check",
            3,
            vol_failures,
            details=f"vehicles={total_veh}, telemetry={total_tel}, service={total_srv}",
        )

        # 7. Pipeline status check
        failed_pipelines = session.query(func.count(PipelineRun.id)).filter(
            PipelineRun.status == "FAILED"
        ).scalar() or 0
        total_pipelines = session.query(func.count(PipelineRun.id)).scalar() or 0
        record_check("pipelines", "Pipeline execution health", max(1, total_pipelines), failed_pipelines)

        session.commit()

        total_checked = sum(r["records_checked"] for r in results)
        total_failed = sum(r["failed_count"] for r in results)
        passed_checks = sum(1 for r in results if r["status"] == "PASS")
        failed_checks = len(results) - passed_checks
        quality_pct = round(100.0 * max(0, total_checked - total_failed) / max(1, total_checked), 4)

        return {
            "run_id": run_id,
            "total_records_checked": total_checked,
            "total_checks": len(results),
            "passed_checks": passed_checks,
            "failed_checks": failed_checks,
            "quality_percentage": quality_pct,
            "latest_check_time": datetime.now(timezone.utc).isoformat(),
            "checks": results,
        }
    finally:
        if own_db:
            session.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
    summary = run_data_quality_suite()
    print(json.dumps(summary, indent=2))
