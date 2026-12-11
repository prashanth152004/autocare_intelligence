"""Tests for synthetic data integrity, Bronze/Silver cleansing, streaming guarantees, and DQ suite."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd

from backend.app.database import SessionLocal
from backend.app.models import DimVehicle, FactService, FactTelemetry, ServiceCase, TelemetryEvent, Vehicle
from orchestration.data_quality import run_data_quality_suite
from streaming.lakehouse import cleanse_telemetry_df
from streaming.stream_processor import TelemetryStreamProcessor


def test_warehouse_star_schema_populated():
    db = SessionLocal()
    try:
        assert db.query(Vehicle).count() == 120
        assert db.query(DimVehicle).count() == 120
        assert db.query(FactTelemetry).count() >= 1200
        assert db.query(FactService).count() == 320
    finally:
        db.close()


def test_silver_cleansing_rejects_bad_records_and_deduplicates():
    raw = pd.DataFrame(
        [
            {"event_id": "E1", "vehicle_id": "VEH-00001", "timestamp": "2026-12-01T10:00:00Z", "rpm": 2100, "temperature": 85.0, "battery": 13.1, "vibration": 0.25},
            {"event_id": "E1", "vehicle_id": "VEH-00001", "timestamp": "2026-12-01T10:00:00Z", "rpm": 2100, "temperature": 85.0, "battery": 13.1, "vibration": 0.25},
            {"event_id": "E2", "vehicle_id": "VEH-00001", "timestamp": "2026-12-01T10:01:00Z", "rpm": 99999, "temperature": 85.0, "battery": 13.1, "vibration": 0.25},
            {"event_id": "E3", "vehicle_id": "VEH-99999", "timestamp": "2026-12-01T10:02:00Z", "rpm": 2200, "temperature": 86.0, "battery": 13.0, "vibration": 0.22},
        ]
    )
    clean, rejected = cleanse_telemetry_df(raw, valid_vehicles={"VEH-00001"})
    assert len(clean) == 1
    assert clean.iloc[0]["event_id"] == "E1"
    assert len(rejected) == 3


def test_stream_processor_dedup_dlq_and_late_events():
    proc = TelemetryStreamProcessor(late_threshold_seconds=60)
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        evt = {
            "event_id": "TEL-TEST-001",
            "vehicle_id": "VEH-00001",
            "timestamp": now.isoformat(),
            "rpm": 2400,
            "temperature": 88.5,
            "battery": 13.2,
            "vibration": 0.25,
        }
        r1 = proc.process_telemetry_event(evt, db=db, source="pytest")
        assert r1["status"] == "processed"

        # Duplicate should be skipped
        r2 = proc.process_telemetry_event(evt, db=db, source="pytest")
        assert r2["status"] == "duplicate"

        # Late / out-of-order event should be flagged is_late_event=True
        late_evt = {
            "event_id": "TEL-TEST-002",
            "vehicle_id": "VEH-00001",
            "timestamp": (now - timedelta(minutes=30)).isoformat(),
            "rpm": 2500,
            "temperature": 89.0,
            "battery": 13.0,
            "vibration": 0.28,
        }
        r3 = proc.process_telemetry_event(late_evt, db=db, source="pytest")
        assert r3["status"] == "processed"
        assert r3["is_late_event"] is True

        # Invalid sensor reading routed to DLQ
        bad_evt = {
            "event_id": "TEL-TEST-BAD",
            "vehicle_id": "VEH-00001",
            "timestamp": now.isoformat(),
            "rpm": -50,
            "temperature": 450.0,
            "battery": 13.0,
            "vibration": 0.2,
        }
        r4 = proc.process_telemetry_event(bad_evt, db=db, source="pytest")
        assert r4["status"] == "dlq"
        assert db.query(TelemetryEvent).filter_by(event_id="TEL-TEST-001").first() is not None
    finally:
        db.close()


def test_rule4_critical_diagnostic_creates_service_case():
    proc = TelemetryStreamProcessor()
    db = SessionLocal()
    try:
        res = proc.process_diagnostic_event(
            {
                "diagnostic_id": "DIA-TEST-CRIT-1",
                "vehicle_id": "VEH-00002",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "code": "P0A80",
                "component": "Battery Pack",
                "severity": "Critical",
                "description": "Battery cell imbalance",
            },
            db=db,
        )
        assert res["status"] == "processed"
        assert res["service_case_id"] is not None
        assert db.query(ServiceCase).filter_by(case_id=res["service_case_id"]).first() is not None
    finally:
        db.close()


def test_data_quality_suite_passes():
    summary = run_data_quality_suite()
    assert summary["total_checks"] >= 15
    assert summary["quality_percentage"] == 100.0
    assert summary["failed_checks"] == 0
