"""
AutoCare Intelligence — Real-Time Stream Event Processor.

Handles:
- Schema validation & sensor range checks
- Duplicate event prevention (in-memory LRU + DB primary key)
- Late-arriving & out-of-order event detection via per-vehicle watermark
- Dead-letter queue (DLQ) routing for malformed/invalid/orphan events
- Bronze JSONL append + OLTP & Star Schema Warehouse persistence
- Real-time anomaly detection & Automation Rule 1 / Rule 4 triggers
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.database import SessionLocal
from backend.app.models import (
    Alert,
    AlertAuditHistory,
    DiagnosticEvent,
    DimDate,
    DimVehicle,
    FactTelemetry,
    ServiceCase,
    TelemetryEvent,
    Vehicle,
)
from streaming.lakehouse import SENSOR_BOUNDS, append_to_bronze

logger = logging.getLogger("autocare.stream_processor")


class TelemetryStreamProcessor:
    """Stateful stream processor with deduplication, watermarks, DLQ, and retry."""

    def __init__(
        self,
        max_dedup_cache: int = 20000,
        late_threshold_seconds: int = 300,
        on_processed: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_dlq: Optional[Callable[[Dict[str, Any], str], None]] = None,
        on_alert: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self._seen_events: OrderedDict[str, float] = OrderedDict()
        self._max_dedup_cache = max_dedup_cache
        self._vehicle_watermarks: Dict[str, datetime] = {}
        self._late_threshold = timedelta(seconds=late_threshold_seconds)
        self._on_processed = on_processed
        self._on_dlq = on_dlq
        self._on_alert = on_alert
        self.metrics: Dict[str, Any] = {
            "received": 0,
            "processed": 0,
            "duplicates_skipped": 0,
            "dlq_routed": 0,
            "late_events": 0,
            "anomalies_detected": 0,
            "retries": 0,
        }

    def _is_duplicate_cached(self, event_id: str) -> bool:
        if event_id in self._seen_events:
            return True
        return False

    def _remember_event(self, event_id: str) -> None:
        self._seen_events[event_id] = time.time()
        if len(self._seen_events) > self._max_dedup_cache:
            self._seen_events.popitem(last=False)

    def _route_to_dlq(self, raw_payload: Dict[str, Any], reason: str) -> None:
        self.metrics["dlq_routed"] += 1
        settings = get_settings()
        dlq_dir = Path(settings.LOCAL_LAKE_PATH) / "bronze" / "dlq"
        dlq_dir.mkdir(parents=True, exist_ok=True)
        dlq_file = dlq_dir / f"stream_dlq_{datetime.now(timezone.utc).strftime('%Y-%m-%d')}.jsonl"
        record = {
            "dlq_timestamp": datetime.now(timezone.utc).isoformat(),
            "reason": reason,
            "payload": raw_payload,
        }
        with dlq_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, default=str) + "\n")
        if self._on_dlq:
            self._on_dlq(raw_payload, reason)
        logger.warning("Routed event to DLQ (%s): %s", reason, raw_payload.get("event_id"))

    def validate_telemetry(self, payload: Dict[str, Any]) -> Tuple[bool, str, Optional[datetime]]:
        required = ("event_id", "vehicle_id", "timestamp", "rpm", "temperature", "battery", "vibration")
        for field in required:
            if field not in payload or payload[field] is None or str(payload[field]).strip() == "":
                return False, f"missing_required_field:{field}", None
        try:
            ts_str = str(payload["timestamp"]).replace("Z", "+00:00")
            ts = datetime.fromisoformat(ts_str)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
        except Exception:
            return False, "invalid_timestamp_format", None

        for sensor, (low, high) in SENSOR_BOUNDS.items():
            try:
                val = float(payload[sensor])
            except (TypeError, ValueError):
                return False, f"non_numeric_sensor:{sensor}", None
            if val < low or val > high:
                return False, f"out_of_range:{sensor}={val}", None
        return True, "", ts

    def _score_anomaly(self, rpm: int, temp: float, battery: float, vibration: float) -> Tuple[bool, float, Optional[str]]:
        # Try Isolation Forest artifact if available, combined with deterministic domain thresholds
        abnormal_sensor = None
        if temp > 99.0:
            abnormal_sensor = "temperature"
        elif vibration > 0.62:
            abnormal_sensor = "vibration"
        elif battery < 11.8:
            abnormal_sensor = "battery"
        elif rpm > 4800:
            abnormal_sensor = "rpm"

        heuristic_score = min(
            1.0,
            max(
                0.0,
                max(0.0, (temp - 88.0) / 35.0) * 0.45
                + max(0.0, (vibration - 0.35) / 1.0) * 0.35
                + max(0.0, (12.2 - battery) / 2.5) * 0.25
                + max(0.0, (rpm - 3500) / 3000.0) * 0.20,
            ),
        )
        is_anomaly = abnormal_sensor is not None or heuristic_score >= 0.55
        return is_anomaly, round(heuristic_score, 4), abnormal_sensor

    def process_telemetry_event(
        self,
        payload: Dict[str, Any],
        db: Optional[Session] = None,
        source: str = "kafka_stream",
        max_retries: int = 3,
    ) -> Dict[str, Any]:
        """Validate, deduplicate, persist, and trigger anomaly/alert rules."""
        self.metrics["received"] += 1
        valid, reason, event_ts = self.validate_telemetry(payload)
        if not valid or event_ts is None:
            self._route_to_dlq(payload, reason)
            return {"status": "dlq", "reason": reason}

        event_id = str(payload["event_id"])
        vehicle_id = str(payload["vehicle_id"])

        if self._is_duplicate_cached(event_id):
            self.metrics["duplicates_skipped"] += 1
            return {"status": "duplicate", "event_id": event_id}

        # Late / out-of-order check
        now_utc = datetime.now(timezone.utc)
        prev_wm = self._vehicle_watermarks.get(vehicle_id)
        is_late = False
        if (now_utc - event_ts) > self._late_threshold or (prev_wm is not None and event_ts < prev_wm):
            is_late = True
            self.metrics["late_events"] += 1
        if prev_wm is None or event_ts > prev_wm:
            self._vehicle_watermarks[vehicle_id] = event_ts

        # Persist raw copy to Bronze layer
        append_to_bronze("telemetry", [payload], source=source)

        rpm = int(float(payload["rpm"]))
        temperature = round(float(payload["temperature"]), 2)
        battery = round(float(payload["battery"]), 2)
        vibration = round(float(payload["vibration"]), 3)
        is_anomaly, anomaly_score, abnormal_sensor = self._score_anomaly(rpm, temperature, battery, vibration)
        if is_anomaly:
            self.metrics["anomalies_detected"] += 1

        own_session = db is None
        attempt = 0
        while True:
            attempt += 1
            session = db or SessionLocal()
            try:
                # Check DB duplicate & FK vehicle existence
                if session.query(TelemetryEvent.event_id).filter_by(event_id=event_id).first():
                    self._remember_event(event_id)
                    self.metrics["duplicates_skipped"] += 1
                    return {"status": "duplicate", "event_id": event_id}

                vehicle = session.query(Vehicle).filter_by(vehicle_id=vehicle_id).first()
                if not vehicle:
                    self._route_to_dlq(payload, f"unknown_vehicle_id:{vehicle_id}")
                    return {"status": "dlq", "reason": f"unknown_vehicle_id:{vehicle_id}"}

                tel_row = TelemetryEvent(
                    event_id=event_id,
                    vehicle_id=vehicle_id,
                    event_timestamp=event_ts,
                    rpm=rpm,
                    temperature=temperature,
                    battery=battery,
                    vibration=vibration,
                    is_anomaly=is_anomaly,
                    anomaly_score=anomaly_score,
                    abnormal_sensor=abnormal_sensor,
                    ingestion_source=source,
                    is_late_event=is_late,
                )
                session.add(tel_row)

                # Also persist into dw.fact_telemetry if dim_vehicle exists
                dim_veh = session.query(DimVehicle).filter_by(vehicle_id=vehicle_id).first()
                if dim_veh:
                    dk = int(event_ts.strftime("%Y%m%d"))
                    if not session.query(DimDate.date_key).filter_by(date_key=dk).first():
                        latest_dk = session.query(DimDate.date_key).order_by(DimDate.date_key.desc()).first()
                        dk = latest_dk[0] if latest_dk else dk
                    if session.query(DimDate.date_key).filter_by(date_key=dk).first():
                        session.add(
                            FactTelemetry(
                                event_id=event_id,
                                vehicle_sk=dim_veh.vehicle_sk,
                                date_key=dk,
                                event_timestamp=event_ts,
                                rpm=rpm,
                                temperature=temperature,
                                battery=battery,
                                vibration=vibration,
                                is_anomaly=is_anomaly,
                                anomaly_score=anomaly_score,
                            )
                        )

                # Create real-time alert on severe telemetry anomaly (with dedup)
                created_alert = None
                if is_anomaly and anomaly_score >= 0.65:
                    dedup_key = f"stream_anomaly:{vehicle_id}:{abnormal_sensor or 'multi'}"
                    existing_alert = (
                        session.query(Alert)
                        .filter(Alert.dedup_key == dedup_key, Alert.status.in_(["Open", "Acknowledged", "Assigned"]))
                        .first()
                    )
                    if not existing_alert:
                        aid = f"ALT-{uuid.uuid4().hex[:8].upper()}"
                        reason_txt = (
                            f"Live telemetry anomaly on {vehicle_id}: {abnormal_sensor or 'sensor'} "
                            f"(temp={temperature}C, vib={vibration}g, bat={battery}V, rpm={rpm})"
                        )
                        created_alert = Alert(
                            alert_id=aid,
                            dedup_key=dedup_key,
                            rule_name="RealTimeTelemetryAnomaly",
                            severity="Critical" if anomaly_score >= 0.8 else "High",
                            status="Open",
                            owner="service_engineer",
                            trigger_reason=reason_txt,
                            vehicle_id=vehicle_id,
                            dealer_id=vehicle.dealer_id,
                            component="Thermal Cooling Pump" if abnormal_sensor == "temperature" else "Powertrain",
                        )
                        session.add(created_alert)
                        session.add(
                            AlertAuditHistory(
                                alert_id=aid,
                                action="CREATED",
                                actor="kafka_stream_processor",
                                notes=reason_txt,
                            )
                        )

                session.commit()
                self._remember_event(event_id)
                self.metrics["processed"] += 1

                result = {
                    "status": "processed",
                    "event_id": event_id,
                    "vehicle_id": vehicle_id,
                    "timestamp": event_ts.isoformat(),
                    "rpm": rpm,
                    "temperature": temperature,
                    "battery": battery,
                    "vibration": vibration,
                    "is_anomaly": is_anomaly,
                    "anomaly_score": anomaly_score,
                    "abnormal_sensor": abnormal_sensor,
                    "is_late_event": is_late,
                    "alert_created": created_alert.alert_id if created_alert else None,
                }
                if self._on_processed:
                    self._on_processed(result)
                if created_alert and self._on_alert:
                    self._on_alert({"alert_id": created_alert.alert_id, "vehicle_id": vehicle_id, "severity": created_alert.severity, "trigger_reason": created_alert.trigger_reason})
                return result
            except Exception as exc:
                session.rollback()
                if attempt < max_retries:
                    self.metrics["retries"] += 1
                    time.sleep(0.15 * attempt)
                    continue
                self._route_to_dlq(payload, f"db_error:{exc}")
                return {"status": "error", "reason": str(exc)}
            finally:
                if own_session:
                    session.close()

    def process_diagnostic_event(self, payload: Dict[str, Any], db: Optional[Session] = None) -> Dict[str, Any]:
        """Process diagnostic DTC event and trigger Rule 4 if severity == Critical."""
        required = ("diagnostic_id", "vehicle_id", "timestamp", "code", "component", "severity")
        for field in required:
            if not payload.get(field):
                self._route_to_dlq(payload, f"diag_missing:{field}")
                return {"status": "dlq", "reason": f"diag_missing:{field}"}

        append_to_bronze("diagnostics", [payload], source="kafka_stream")
        own_session = db is None
        session = db or SessionLocal()
        try:
            did = str(payload["diagnostic_id"])
            vid = str(payload["vehicle_id"])
            if session.query(DiagnosticEvent.diagnostic_id).filter_by(diagnostic_id=did).first():
                return {"status": "duplicate", "diagnostic_id": did}

            veh = session.query(Vehicle).filter_by(vehicle_id=vid).first()
            if not veh:
                self._route_to_dlq(payload, f"unknown_vehicle_id:{vid}")
                return {"status": "dlq", "reason": f"unknown_vehicle_id:{vid}"}

            ts = datetime.fromisoformat(str(payload["timestamp"]).replace("Z", "+00:00"))
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)

            diag = DiagnosticEvent(
                diagnostic_id=did,
                vehicle_id=vid,
                event_timestamp=ts,
                code=str(payload["code"]),
                component=str(payload["component"]),
                severity=str(payload["severity"]),
                description=payload.get("description", ""),
            )
            session.add(diag)

            case_id = None
            alert_id = None
            if str(payload["severity"]) == "Critical":
                case_id = f"CASE-{uuid.uuid4().hex[:7].upper()}"
                session.add(
                    ServiceCase(
                        case_id=case_id,
                        vehicle_id=vid,
                        dealer_id=veh.dealer_id,
                        diagnostic_code=str(payload["code"]),
                        component=str(payload["component"]),
                        priority="Critical",
                        status="Open",
                        recommended_action=f"Critical DTC {payload['code']} on {payload['component']}: Immediate bay assignment",
                    )
                )
                dedup_key = f"rule4_critical_dtc:{vid}:{payload['code']}"
                if not session.query(Alert).filter(Alert.dedup_key == dedup_key, Alert.status != "Resolved").first():
                    alert_id = f"ALT-{uuid.uuid4().hex[:8].upper()}"
                    reason_txt = f"Rule 4 Triggered: Critical DTC {payload['code']} ({payload['component']}) -> Service Case {case_id}"
                    session.add(
                        Alert(
                            alert_id=alert_id,
                            dedup_key=dedup_key,
                            rule_name="Rule4_CriticalDiagnosticCase",
                            severity="Critical",
                            status="Open",
                            owner="service_engineer",
                            trigger_reason=reason_txt,
                            vehicle_id=vid,
                            dealer_id=veh.dealer_id,
                            component=str(payload["component"]),
                        )
                    )
                    session.add(
                        AlertAuditHistory(
                            alert_id=alert_id,
                            action="CREATED",
                            actor="decision_engine_rule4",
                            notes=reason_txt,
                        )
                    )

            session.commit()
            return {"status": "processed", "diagnostic_id": did, "service_case_id": case_id, "alert_id": alert_id}
        finally:
            if own_session:
                session.close()
