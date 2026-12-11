"""CSV and PDF executive reporting service backed by live database queries."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from fpdf import FPDF
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal
from backend.app.models import (
    Alert,
    DimDealer,
    MLPrediction,
    ServiceRecord,
    SparePart,
    Vehicle,
    WarrantyClaim,
)


def gather_executive_metrics(db: Session) -> Dict[str, Any]:
    total_vehicles = db.query(func.count(Vehicle.vehicle_id)).scalar() or 0
    active_vehicles = db.query(func.count(Vehicle.vehicle_id)).filter(Vehicle.status == "Active").scalar() or 0
    total_dealers = db.query(func.count(DimDealer.dealer_id)).scalar() or 0
    total_services = db.query(func.count(ServiceRecord.service_id)).scalar() or 0
    total_service_cost = float(db.query(func.coalesce(func.sum(ServiceRecord.cost), 0.0)).scalar() or 0.0)
    total_warranty = float(db.query(func.coalesce(func.sum(WarrantyClaim.amount), 0.0)).scalar() or 0.0)
    anomalous_warranty = db.query(func.count(WarrantyClaim.claim_id)).filter(WarrantyClaim.is_anomaly.is_(True)).scalar() or 0
    low_stock_parts = db.query(func.count(SparePart.part_id)).filter(SparePart.stock < SparePart.reorder_threshold).scalar() or 0
    open_critical_alerts = (
        db.query(func.count(Alert.alert_id))
        .filter(Alert.status != "Resolved", Alert.severity == "Critical")
        .scalar()
        or 0
    )
    avg_health = float(db.query(func.coalesce(func.avg(MLPrediction.health_score), 82.0)).scalar() or 82.0)
    at_risk = (
        db.query(func.count(MLPrediction.id))
        .filter(MLPrediction.risk_category.in_(["High Risk", "Critical"]))
        .scalar()
        or 0
    )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_vehicles": total_vehicles,
        "active_vehicles": active_vehicles,
        "vehicles_at_risk": at_risk,
        "avg_health_score": round(avg_health, 2),
        "total_dealers": total_dealers,
        "total_service_visits": total_services,
        "total_service_cost_usd": round(total_service_cost, 2),
        "total_warranty_cost_usd": round(total_warranty, 2),
        "anomalous_warranty_claims": anomalous_warranty,
        "low_stock_parts": low_stock_parts,
        "open_critical_alerts": open_critical_alerts,
    }


def generate_daily_executive_summary() -> Dict[str, Any]:
    db = SessionLocal()
    try:
        summary = gather_executive_metrics(db)
        reports_dir = Path("data/gold/reports")
        reports_dir.mkdir(parents=True, exist_ok=True)
        out = reports_dir / f"executive_summary_{datetime.now(timezone.utc).strftime('%Y%m%d')}.json"
        out.write_text(json.dumps(summary, indent=2))
        return summary
    finally:
        db.close()


def build_csv_report(db: Session, report_type: str = "executive") -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)

    if report_type == "warranty":
        writer.writerow(["claim_id", "vehicle_id", "dealer_id", "component", "claim_date", "amount_usd", "status", "is_anomaly", "anomaly_reason"])
        rows = db.query(WarrantyClaim).order_by(WarrantyClaim.claim_date.desc()).limit(500).all()
        for r in rows:
            writer.writerow([r.claim_id, r.vehicle_id, r.dealer_id, r.component, r.claim_date, r.amount, r.status, r.is_anomaly, r.anomaly_reason or ""])
    elif report_type == "parts":
        writer.writerow(["part_id", "part_name", "component", "dealer_id", "stock", "reorder_threshold", "monthly_demand", "lead_time_days"])
        rows = db.query(SparePart).order_by((SparePart.reorder_threshold - SparePart.stock).desc()).all()
        for r in rows:
            writer.writerow([r.part_id, r.part_name, r.component, r.dealer_id, r.stock, r.reorder_threshold, r.estimated_monthly_demand, r.lead_time])
    elif report_type == "risk":
        writer.writerow(["vehicle_id", "failure_probability", "risk_category", "health_score", "predicted_component", "recommended_action"])
        rows = db.query(MLPrediction).order_by(MLPrediction.failure_probability.desc()).limit(500).all()
        for r in rows:
            writer.writerow([r.vehicle_id, r.failure_probability, r.risk_category, r.health_score, r.predicted_component, r.recommended_action])
    else:
        metrics = gather_executive_metrics(db)
        writer.writerow(["metric", "value"])
        for k, v in metrics.items():
            writer.writerow([k, v])

    return buf.getvalue()


def build_pdf_report(db: Session, report_type: str = "executive") -> bytes:
    metrics = gather_executive_metrics(db)
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, f"AutoCare Intelligence - {report_type.title()} Report", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 7, f"Generated UTC: {metrics['generated_at']}", ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Executive Platform KPIs", ln=True)
    pdf.set_font("Helvetica", "", 10)
    for k, v in metrics.items():
        if k == "generated_at":
            continue
        label = k.replace("_", " ").title()
        pdf.cell(90, 7, label, border=1)
        pdf.cell(90, 7, str(v), border=1, ln=True)

    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Top High-Risk Vehicles (Model A)", ln=True)
    pdf.set_font("Helvetica", "", 9)
    top_risk = db.query(MLPrediction).order_by(MLPrediction.failure_probability.desc()).limit(10).all()
    for p in top_risk:
        pdf.cell(
            0,
            6,
            f"{p.vehicle_id} | Risk: {p.risk_category} ({p.failure_probability*100:.1f}%) | Component: {p.predicted_component}",
            ln=True,
        )

    return bytes(pdf.output())
