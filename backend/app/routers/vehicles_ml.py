"""Vehicles 360, Fleet Health, ML Predictions, and Forecasting Router."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.auth import get_current_user, require_roles
from backend.app.database import get_db
from backend.app.models import (
    DiagnosticEvent,
    DimDealer,
    MLPrediction,
    ServiceRecord,
    TelemetryEvent,
    User,
    Vehicle,
    WarrantyClaim,
)
from ml.predict import load_evaluation_report, load_forecasts
from ml.train_models import train_all_models

router = APIRouter(tags=["Vehicles, Fleet Health & ML"])


@router.get("/api/vehicles")
def list_vehicles(
    search: Optional[str] = Query(None),
    model: Optional[str] = Query(None),
    dealer_id: Optional[str] = Query(None),
    risk_category: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Vehicle, MLPrediction).outerjoin(MLPrediction, Vehicle.vehicle_id == MLPrediction.vehicle_id)
    if search:
        like_pat = f"%{search.strip()}%"
        q = q.filter((Vehicle.vehicle_id.ilike(like_pat)) | (Vehicle.vin.ilike(like_pat)) | (Vehicle.model.ilike(like_pat)))
    if model and model != "all":
        q = q.filter(Vehicle.model == model)
    eff_dealer = dealer_id or (current_user.dealer_id if current_user.role == "dealer_manager" else None)
    if eff_dealer and eff_dealer != "all":
        q = q.filter(Vehicle.dealer_id == eff_dealer)
    if risk_category and risk_category != "all":
        q = q.filter(MLPrediction.risk_category == risk_category)

    total = q.count()
    rows = q.order_by(MLPrediction.failure_probability.desc(), Vehicle.vehicle_id.asc()).offset((page - 1) * page_size).limit(page_size).all()

    items = []
    for v, p in rows:
        items.append(
            {
                "vehicle_id": v.vehicle_id,
                "vin": v.vin,
                "model": v.model,
                "variant": v.variant,
                "powertrain": v.powertrain,
                "dealer_id": v.dealer_id,
                "odometer_km": v.odometer_km,
                "manufacture_date": v.manufacture_date.isoformat(),
                "status": v.status,
                "health_score": p.health_score if p else 85.0,
                "failure_probability": p.failure_probability if p else 0.12,
                "risk_category": p.risk_category if p else "Healthy",
                "predicted_component": p.predicted_component if p else "Nominal",
            }
        )
    return {"total": total, "page": page, "page_size": page_size, "items": items}


@router.get("/api/vehicles/{vehicle_id}/health")
def get_vehicle_360_health(
    vehicle_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    veh = db.query(Vehicle).filter(Vehicle.vehicle_id == vehicle_id).first()
    if not veh:
        raise HTTPException(status_code=404, detail=f"Vehicle {vehicle_id} not found")

    dealer = db.query(DimDealer).filter(DimDealer.dealer_id == veh.dealer_id).first()
    pred = db.query(MLPrediction).filter(MLPrediction.vehicle_id == vehicle_id).order_by(MLPrediction.predicted_at.desc()).first()

    telemetry = (
        db.query(TelemetryEvent)
        .filter(TelemetryEvent.vehicle_id == vehicle_id)
        .order_by(TelemetryEvent.event_timestamp.asc())
        .limit(60)
        .all()
    )
    diagnostics = (
        db.query(DiagnosticEvent)
        .filter(DiagnosticEvent.vehicle_id == vehicle_id)
        .order_by(DiagnosticEvent.event_timestamp.desc())
        .all()
    )
    services = (
        db.query(ServiceRecord)
        .filter(ServiceRecord.vehicle_id == vehicle_id)
        .order_by(ServiceRecord.visit_date.desc())
        .all()
    )
    warranty = (
        db.query(WarrantyClaim)
        .filter(WarrantyClaim.vehicle_id == vehicle_id)
        .order_by(WarrantyClaim.claim_date.desc())
        .all()
    )

    age_years = round((date(2026, 12, 1) - veh.manufacture_date).days / 365.25, 1)
    latest_tel = telemetry[-1] if telemetry else None

    # Build unified chronological vehicle timeline
    timeline: List[Dict[str, Any]] = []
    for t in telemetry:
        if t.is_anomaly:
            timeline.append(
                {
                    "timestamp": t.event_timestamp.isoformat(),
                    "event_type": "Telemetry Anomaly",
                    "severity": "High",
                    "title": f"Abnormal {t.abnormal_sensor or 'sensor'} reading",
                    "detail": f"Temp={t.temperature}C, RPM={t.rpm}, Bat={t.battery}V, Vib={t.vibration}g",
                }
            )
    for d in diagnostics:
        timeline.append(
            {
                "timestamp": d.event_timestamp.isoformat(),
                "event_type": "Diagnostic DTC",
                "severity": d.severity,
                "title": f"{d.code} — {d.component}",
                "detail": d.description or d.component,
            }
        )
    for s in services:
        timeline.append(
            {
                "timestamp": f"{s.visit_date.isoformat()}T10:00:00+00:00",
                "event_type": "Service Visit",
                "severity": "Medium" if "Failure" in s.issue else "Low",
                "title": s.issue,
                "detail": f"Dealer {s.dealer_id} | Cost ${s.cost:,.2f} | {s.turnaround_hours}h",
            }
        )
    for w in warranty:
        timeline.append(
            {
                "timestamp": f"{w.claim_date.isoformat()}T12:00:00+00:00",
                "event_type": "Warranty Claim",
                "severity": "High" if w.is_anomaly else "Low",
                "title": f"Claim {w.claim_id} ({w.component})",
                "detail": f"${w.amount:,.2f} — {w.status}",
            }
        )
    timeline.sort(key=lambda x: x["timestamp"], reverse=True)

    return {
        "vehicle": {
            "vehicle_id": veh.vehicle_id,
            "vin": veh.vin,
            "model": veh.model,
            "variant": veh.variant,
            "powertrain": veh.powertrain,
            "manufacture_date": veh.manufacture_date.isoformat(),
            "warranty_expiry_date": veh.warranty_expiry_date.isoformat(),
            "vehicle_age_years": age_years,
            "odometer_km": veh.odometer_km,
            "status": veh.status,
            "dealer_id": veh.dealer_id,
            "dealer_name": dealer.dealer_name if dealer else veh.dealer_id,
        },
        "health": {
            "health_score": pred.health_score if pred else 85.0,
            "failure_probability": pred.failure_probability if pred else 0.12,
            "risk_category": pred.risk_category if pred else "Healthy",
            "predicted_component": pred.predicted_component if pred else "Nominal",
            "recommended_action": pred.recommended_action if pred else "Continue standard telemetry monitoring.",
            "contributing_features": json.loads(pred.top_contributing_features) if pred else [],
        },
        "latest_telemetry": (
            {
                "timestamp": latest_tel.event_timestamp.isoformat(),
                "rpm": latest_tel.rpm,
                "temperature": latest_tel.temperature,
                "battery": latest_tel.battery,
                "vibration": latest_tel.vibration,
                "is_anomaly": latest_tel.is_anomaly,
            }
            if latest_tel
            else None
        ),
        "telemetry_trends": [
            {
                "timestamp": t.event_timestamp.strftime("%m-%d %H:%M"),
                "temperature": t.temperature,
                "rpm": t.rpm,
                "battery": t.battery,
                "vibration": t.vibration,
                "is_anomaly": t.is_anomaly,
            }
            for t in telemetry
        ],
        "diagnostic_history": [
            {
                "diagnostic_id": d.diagnostic_id,
                "timestamp": d.event_timestamp.isoformat(),
                "code": d.code,
                "component": d.component,
                "severity": d.severity,
                "description": d.description,
            }
            for d in diagnostics
        ],
        "service_history": [
            {
                "service_id": s.service_id,
                "visit_date": s.visit_date.isoformat(),
                "dealer_id": s.dealer_id,
                "issue": s.issue,
                "component": s.component,
                "cost": s.cost,
                "turnaround_hours": s.turnaround_hours,
                "repeat_visit": s.repeat_visit,
            }
            for s in services
        ],
        "warranty_history": [
            {
                "claim_id": w.claim_id,
                "claim_date": w.claim_date.isoformat(),
                "component": w.component,
                "amount": w.amount,
                "status": w.status,
                "is_anomaly": w.is_anomaly,
            }
            for w in warranty
        ],
        "timeline": timeline[:40],
    }


@router.get("/api/fleet-health")
def get_fleet_health(
    risk_category: Optional[str] = Query(None),
    model: Optional[str] = Query(None),
    dealer_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(Vehicle, MLPrediction)
        .join(MLPrediction, Vehicle.vehicle_id == MLPrediction.vehicle_id)
        .all()
    )
    tier_counts = defaultdict(int)
    model_risk: Dict[str, Dict[str, int]] = defaultdict(lambda: {"model": "", "Healthy": 0, "Moderate Risk": 0, "High Risk": 0, "Critical": 0})
    dealer_risk: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"dealer_id": "", "at_risk_count": 0, "total": 0, "avg_health": 0.0, "_sum": 0.0})

    filtered_vehicles = []
    for v, p in rows:
        if model and model != "all" and v.model != model:
            continue
        if dealer_id and dealer_id != "all" and v.dealer_id != dealer_id:
            continue

        tier_counts[p.risk_category] += 1
        model_risk[v.model]["model"] = v.model
        model_risk[v.model][p.risk_category] += 1

        dealer_risk[v.dealer_id]["dealer_id"] = v.dealer_id
        dealer_risk[v.dealer_id]["total"] += 1
        dealer_risk[v.dealer_id]["_sum"] += p.health_score
        if p.risk_category in ("High Risk", "Critical"):
            dealer_risk[v.dealer_id]["at_risk_count"] += 1

        if not risk_category or risk_category == "all" or p.risk_category == risk_category:
            filtered_vehicles.append(
                {
                    "vehicle_id": v.vehicle_id,
                    "model": v.model,
                    "variant": v.variant,
                    "dealer_id": v.dealer_id,
                    "health_score": p.health_score,
                    "failure_probability": p.failure_probability,
                    "risk_category": p.risk_category,
                    "predicted_component": p.predicted_component,
                    "recommended_action": p.recommended_action,
                }
            )

    filtered_vehicles.sort(key=lambda x: x["failure_probability"], reverse=True)
    dealer_summary = []
    for d in dealer_risk.values():
        d["avg_health"] = round(d["_sum"] / max(1, d["total"]), 1)
        del d["_sum"]
        dealer_summary.append(d)
    dealer_summary.sort(key=lambda x: x["at_risk_count"], reverse=True)

    total = sum(tier_counts.values())
    return {
        "summary": {
            "total_fleet": total,
            "healthy": tier_counts["Healthy"],
            "moderate_risk": tier_counts["Moderate Risk"],
            "high_risk": tier_counts["High Risk"],
            "critical": tier_counts["Critical"],
            "at_risk_total": tier_counts["High Risk"] + tier_counts["Critical"],
        },
        "distribution": [{"tier": t, "count": tier_counts[t]} for t in ["Healthy", "Moderate Risk", "High Risk", "Critical"]],
        "model_wise_risk": list(model_risk.values()),
        "dealer_wise_risk": dealer_summary[:15],
        "vehicles": filtered_vehicles[:limit],
    }


@router.get("/api/failure-risk")
def get_failure_risk(
    risk_category: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(MLPrediction, Vehicle).join(Vehicle, MLPrediction.vehicle_id == Vehicle.vehicle_id)
    if risk_category and risk_category != "all":
        q = q.filter(MLPrediction.risk_category == risk_category)
    rows = q.order_by(MLPrediction.failure_probability.desc()).limit(limit).all()

    report = load_evaluation_report()
    return {
        "model_report": report.get("models", {}).get("model_a_failure_risk", {}),
        "predictions": [
            {
                "vehicle_id": p.vehicle_id,
                "model": v.model,
                "variant": v.variant,
                "dealer_id": v.dealer_id,
                "failure_probability": p.failure_probability,
                "risk_category": p.risk_category,
                "health_score": p.health_score,
                "predicted_component": p.predicted_component,
                "contributing_features": json.loads(p.top_contributing_features),
                "recommended_action": p.recommended_action,
            }
            for p, v in rows
        ],
    }


@router.get("/api/risk")
def get_unified_risk_intelligence(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Combined ML Intelligence endpoint (Failure Risk + Sensor Anomaly + Warranty Anomaly metrics)."""
    report = load_evaluation_report()
    recent_anomalies = (
        db.query(TelemetryEvent)
        .filter(TelemetryEvent.is_anomaly.is_(True))
        .order_by(TelemetryEvent.event_timestamp.desc())
        .limit(25)
        .all()
    )
    return {
        "evaluation_report": report,
        "recent_sensor_anomalies": [
            {
                "event_id": t.event_id,
                "vehicle_id": t.vehicle_id,
                "timestamp": t.event_timestamp.isoformat(),
                "rpm": t.rpm,
                "temperature": t.temperature,
                "battery": t.battery,
                "vibration": t.vibration,
                "anomaly_score": t.anomaly_score,
                "abnormal_sensor": t.abnormal_sensor,
            }
            for t in recent_anomalies
        ],
    }


@router.get("/api/forecasts")
def get_service_forecasts(
    current_user: User = Depends(get_current_user),
):
    forecasts = load_forecasts()
    report = load_evaluation_report()
    return {
        "metrics": report.get("models", {}).get("model_c_service_forecast", {}),
        **forecasts,
    }


@router.post("/api/ml/retrain")
def retrain_models(
    current_user: User = Depends(require_roles("admin", "service_engineer", "analyst")),
):
    report = train_all_models()
    return {"status": "ok", "message": "All 4 ML models retrained and predictions persisted.", "report": report}
