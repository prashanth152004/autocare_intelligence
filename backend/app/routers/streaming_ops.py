"""Live Telemetry Streaming, Alerts & Automation, Data Quality, and Pipeline Monitoring Router."""

from __future__ import annotations

import asyncio
import json
import random
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from automation.decision_engine import run_all_automation_rules
from automation.notifications import send_all_notifications
from backend.app.auth import get_current_user, require_roles
from backend.app.database import get_db
from backend.app.models import (
    Alert,
    AlertAuditHistory,
    DQCheckRun,
    PipelineRun,
    TelemetryEvent,
    User,
    Vehicle,
)
from backend.app.schemas import (
    AlertActionRequest,
    LiveEventSimulateRequest,
    TelemetryIngestRequest,
)
from backend.app.services.live_hub import live_hub
from orchestration.data_quality import run_data_quality_suite
from streaming.kafka_producer import build_diagnostic_event, build_telemetry_event
from streaming.lakehouse import run_seed_to_lake_and_warehouse

router = APIRouter(tags=["Streaming, Alerts, DQ & Pipelines"])


def _build_live_snapshot(db: Session) -> dict:
    total_events = db.query(func.count(TelemetryEvent.event_id)).scalar() or 0
    latest_rows = db.query(TelemetryEvent).order_by(TelemetryEvent.event_timestamp.desc()).limit(25).all()
    anom_count = db.query(func.count(TelemetryEvent.event_id)).filter(TelemetryEvent.is_anomaly.is_(True)).scalar() or 0
    active_vehicles = db.query(func.count(func.distinct(TelemetryEvent.vehicle_id))).scalar() or 0

    agg = db.query(
        func.avg(TelemetryEvent.temperature),
        func.avg(TelemetryEvent.rpm),
        func.avg(TelemetryEvent.battery),
    ).first()

    avg_temp = round(float(agg[0] or 84.0), 2)
    avg_rpm = round(float(agg[1] or 2250.0), 1)
    avg_bat = round(float(agg[2] or 13.2), 2)

    stream_processed = live_hub.processor.metrics["processed"]
    eps = round(max(1.2, stream_processed / 10.0) if stream_processed > 0 else 4.8, 2)

    return {
        "live_status": "CONNECTED",
        "incoming_event_count": total_events,
        "events_per_second": eps,
        "active_vehicles": active_vehicles,
        "avg_temperature": avg_temp,
        "avg_rpm": avg_rpm,
        "avg_battery": avg_bat,
        "abnormal_readings_count": anom_count,
        "stream_metrics": live_hub.processor.metrics,
        "latest_events": [
            {
                "event_id": r.event_id,
                "vehicle_id": r.vehicle_id,
                "timestamp": r.event_timestamp.isoformat(),
                "rpm": r.rpm,
                "temperature": r.temperature,
                "battery": r.battery,
                "vibration": r.vibration,
                "is_anomaly": r.is_anomaly,
                "anomaly_score": r.anomaly_score,
                "abnormal_sensor": r.abnormal_sensor,
                "ingestion_source": r.ingestion_source,
                "is_late_event": r.is_late_event,
            }
            for r in latest_rows
        ],
    }


@router.get("/api/events/live")
async def get_live_events(
    request: Request,
    stream: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if stream or "text/event-stream" in request.headers.get("accept", ""):
        queue = live_hub.subscribe()

        async def event_generator():
            try:
                snap = _build_live_snapshot(db)
                yield f"data: {json.dumps(snap)}\n\n"
                while True:
                    if await request.is_disconnected():
                        break
                    try:
                        item = await asyncio.wait_for(queue.get(), timeout=5.0)
                        yield f"data: {json.dumps({'type': 'telemetry', 'event': item, 'metrics': live_hub.processor.metrics})}\n\n"
                    except asyncio.TimeoutError:
                        yield f"data: {json.dumps({'type': 'heartbeat', 'ts': datetime.now(timezone.utc).isoformat()})}\n\n"
            finally:
                live_hub.unsubscribe(queue)

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    return _build_live_snapshot(db)


@router.post("/api/events/ingest")
def ingest_single_telemetry_event(
    payload: TelemetryIngestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = live_hub.processor.process_telemetry_event(payload.model_dump(), db=db, source="api_ingest")
    return res


@router.post("/api/events/simulate")
def simulate_live_stream_batch(
    payload: LiveEventSimulateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "service_engineer", "analyst")),
):
    vids = [r[0] for r in db.query(Vehicle.vehicle_id).limit(100).all()]
    if not vids:
        raise HTTPException(status_code=400, detail="No vehicles found in database")

    results = []
    for _ in range(payload.count):
        vid = payload.vehicle_id if payload.vehicle_id in vids else random.choice(vids)
        anom = payload.inject_anomaly or (random.random() < 0.15)
        evt = build_telemetry_event(vid, inject_anomaly=anom)
        res = live_hub.processor.process_telemetry_event(evt, db=db, source="kafka_simulator")
        results.append(res)

    diag_res = None
    if payload.inject_critical_dtc:
        vid = payload.vehicle_id if payload.vehicle_id in vids else random.choice(vids)
        diag_evt = build_diagnostic_event(vid, critical=True)
        diag_res = live_hub.processor.process_diagnostic_event(diag_evt, db=db)

    return {
        "status": "ok",
        "events_simulated": len(results),
        "processed_events": results[:10],
        "diagnostic_triggered": diag_res,
        "stream_metrics": live_hub.processor.metrics,
    }


@router.websocket("/ws/telemetry")
async def websocket_telemetry(websocket: WebSocket):
    await websocket.accept()
    queue = live_hub.subscribe()
    try:
        while True:
            event = await queue.get()
            await websocket.send_json(event)
    except WebSocketDisconnect:
        live_hub.unsubscribe(queue)


@router.get("/api/alerts")
def list_alerts(
    status: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    rule_name: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=300),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Alert)
    if current_user.role == "dealer_manager" and current_user.dealer_id:
        q = q.filter((Alert.dealer_id == current_user.dealer_id) | (Alert.dealer_id.is_(None)))
    if status and status != "all":
        q = q.filter(Alert.status == status)
    if severity and severity != "all":
        q = q.filter(Alert.severity == severity)
    if rule_name and rule_name != "all":
        q = q.filter(Alert.rule_name == rule_name)

    rows = q.order_by(Alert.created_at.desc()).limit(limit).all()
    counts = {
        "open": db.query(func.count(Alert.alert_id)).filter(Alert.status == "Open").scalar() or 0,
        "acknowledged": db.query(func.count(Alert.alert_id)).filter(Alert.status == "Acknowledged").scalar() or 0,
        "resolved": db.query(func.count(Alert.alert_id)).filter(Alert.status == "Resolved").scalar() or 0,
        "critical_active": db.query(func.count(Alert.alert_id)).filter(Alert.status != "Resolved", Alert.severity == "Critical").scalar() or 0,
    }
    return {
        "counts": counts,
        "items": [
            {
                "alert_id": a.alert_id,
                "rule_name": a.rule_name,
                "severity": a.severity,
                "status": a.status,
                "owner": a.owner,
                "trigger_reason": a.trigger_reason,
                "vehicle_id": a.vehicle_id,
                "dealer_id": a.dealer_id,
                "component": a.component,
                "created_at": a.created_at.isoformat(),
                "updated_at": a.updated_at.isoformat(),
            }
            for a in rows
        ],
    }


@router.post("/api/alerts/evaluate")
def evaluate_automation_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "service_engineer", "dealer_manager")),
):
    summary = run_all_automation_rules(db=db, notify=True)
    return {"status": "ok", "summary": summary}


@router.post("/api/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: str,
    payload: AlertActionRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "service_engineer", "dealer_manager")),
):
    alert = db.query(Alert).filter(Alert.alert_id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    alert.status = "Acknowledged"
    alert.owner = (payload.owner if payload and payload.owner else None) or current_user.username
    db.add(
        AlertAuditHistory(
            alert_id=alert_id,
            action="ACKNOWLEDGED",
            actor=current_user.username,
            notes=(payload.notes if payload and payload.notes else "Alert acknowledged via operations console"),
        )
    )
    db.commit()
    return {"status": "ok", "alert_id": alert_id, "new_status": alert.status, "owner": alert.owner}


@router.post("/api/alerts/{alert_id}/assign")
def assign_alert(
    alert_id: str,
    payload: AlertActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "service_engineer", "dealer_manager")),
):
    alert = db.query(Alert).filter(Alert.alert_id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    if not payload.owner:
        raise HTTPException(status_code=400, detail="Owner is required for assignment")
    alert.status = "Assigned"
    alert.owner = payload.owner
    db.add(
        AlertAuditHistory(
            alert_id=alert_id,
            action="ASSIGNED",
            actor=current_user.username,
            notes=payload.notes or f"Assigned to {payload.owner}",
        )
    )
    db.commit()
    return {"status": "ok", "alert_id": alert_id, "new_status": alert.status, "owner": alert.owner}


@router.post("/api/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: str,
    payload: AlertActionRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "service_engineer", "dealer_manager")),
):
    alert = db.query(Alert).filter(Alert.alert_id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    alert.status = "Resolved"
    db.add(
        AlertAuditHistory(
            alert_id=alert_id,
            action="RESOLVED",
            actor=current_user.username,
            notes=(payload.notes if payload and payload.notes else "Condition verified and resolved"),
        )
    )
    db.commit()
    return {"status": "ok", "alert_id": alert_id, "new_status": alert.status}


@router.get("/api/alerts/{alert_id}/history")
def get_alert_history(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(AlertAuditHistory).filter(AlertAuditHistory.alert_id == alert_id).order_by(AlertAuditHistory.created_at.asc()).all()
    return {
        "alert_id": alert_id,
        "history": [
            {
                "id": r.id,
                "action": r.action,
                "actor": r.actor,
                "notes": r.notes,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.post("/api/alerts/test-notification")
def trigger_test_notification(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "service_engineer")),
):
    res = send_all_notifications(
        title="AutoCare Intelligence Test Notification",
        message=f"Triggered manually by {current_user.username} to verify SMTP/Slack/Teams integrations.",
        severity="High",
        db=db,
    )
    return {"status": "ok", "results": res}


@router.get("/api/data-quality")
def get_data_quality_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    latest = db.query(DQCheckRun).order_by(DQCheckRun.checked_at.desc()).first()
    if not latest:
        return run_data_quality_suite(db=db)

    checks = db.query(DQCheckRun).filter(DQCheckRun.run_id == latest.run_id).all()
    total_checked = sum(c.records_checked for c in checks)
    total_failed = sum(c.failed_count for c in checks)
    passed_checks = sum(1 for c in checks if c.status == "PASS")
    failed_checks = len(checks) - passed_checks
    quality_pct = round(100.0 * max(0, total_checked - total_failed) / max(1, total_checked), 4)

    return {
        "run_id": latest.run_id,
        "total_records_checked": total_checked,
        "total_checks": len(checks),
        "passed_checks": passed_checks,
        "failed_checks": failed_checks,
        "quality_percentage": quality_pct,
        "latest_check_time": latest.checked_at.isoformat(),
        "checks": [
            {
                "dataset": c.dataset_name,
                "check_name": c.check_name,
                "records_checked": c.records_checked,
                "passed_count": c.passed_count,
                "failed_count": c.failed_count,
                "status": c.status,
                "details": c.details,
            }
            for c in checks
        ],
    }


@router.post("/api/data-quality/run")
def trigger_data_quality_run(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "analyst")),
):
    return run_data_quality_suite(db=db)


@router.get("/api/pipelines")
def get_pipelines_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    runs = db.query(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(30).all()
    dags = [
        {"dag_id": "autocare_end_to_end_pipeline", "schedule": "0 */4 * * *", "description": "Full Bronze -> Silver -> Warehouse -> dbt -> DQ -> ML -> Alerts"},
        {"dag_id": "autocare_vehicle_data_ingestion", "schedule": "0 */4 * * *", "description": "Source ingestion to Bronze data lake"},
        {"dag_id": "autocare_telemetry_batch_processing", "schedule": "0 * * * *", "description": "PySpark telemetry micro-batch aggregation"},
        {"dag_id": "autocare_silver_layer_cleansing", "schedule": "0 * * * *", "description": "Schema validation, dedup, bounds cleansing"},
        {"dag_id": "autocare_warehouse_loading", "schedule": "0 */2 * * *", "description": "Star schema dims & facts incremental load"},
        {"dag_id": "autocare_dbt_transformations", "schedule": "0 */4 * * *", "description": "dbt staging, intermediate, and mart models + tests"},
        {"dag_id": "autocare_data_quality_checks", "schedule": "0 * * * *", "description": "16 automated DQ & referential integrity assertions"},
        {"dag_id": "autocare_ml_model_training", "schedule": "0 2 * * *", "description": "Failure Risk, Sensor Anomaly, Forecast & Warranty ML training"},
        {"dag_id": "autocare_model_refresh", "schedule": "0 4 * * *", "description": "Batch vehicle health & risk scoring refresh"},
        {"dag_id": "autocare_forecast_generation", "schedule": "0 5 * * *", "description": "3-month service demand & parts forecasting"},
        {"dag_id": "autocare_alert_generation", "schedule": "*/30 * * * *", "description": "4-rule decision engine + SMTP/Slack/Teams notifications"},
    ]
    return {
        "dags": dags,
        "recent_runs": [
            {
                "id": r.id,
                "dag_id": r.dag_id,
                "run_id": r.run_id,
                "status": r.status,
                "records_processed": r.records_processed,
                "duration_seconds": r.duration_seconds,
                "error_message": r.error_message,
                "started_at": r.started_at.isoformat(),
                "finished_at": r.finished_at.isoformat() if r.finished_at else None,
            }
            for r in runs
        ],
    }


@router.post("/api/pipelines/run")
def trigger_pipeline_run(
    current_user: User = Depends(require_roles("admin")),
):
    lake_res = run_seed_to_lake_and_warehouse()
    dq_res = run_data_quality_suite()
    alert_res = run_all_automation_rules(notify=False)
    return {
        "status": "ok",
        "lakehouse": lake_res.get("loaded_oltp", {}),
        "data_quality_pct": dq_res.get("quality_percentage"),
        "alerts_evaluated": alert_res,
    }
