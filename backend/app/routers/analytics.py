"""Business Intelligence & Analytics Router (Executive KPIs, Service, Warranty, Dealers, Parts, Diagnostics, Reports)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any, Dict, List, Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.auth import get_current_user, require_roles
from backend.app.database import get_db
from backend.app.models import (
    Alert,
    DiagnosticEvent,
    DimDealer,
    MLPrediction,
    ServiceCase,
    ServiceRecord,
    SparePart,
    TelemetryEvent,
    User,
    Vehicle,
    WarrantyClaim,
)
from backend.app.services.reporting import build_csv_report, build_pdf_report

router = APIRouter(tags=["Analytics & BI"])


def _apply_vehicle_filters(query, model: Optional[str], dealer_id: Optional[str]):
    if model and model != "all":
        query = query.filter(Vehicle.model == model)
    if dealer_id and dealer_id != "all":
        query = query.filter(Vehicle.dealer_id == dealer_id)
    return query


@router.get("/api/dashboard")
def get_executive_dashboard(
    model: Optional[str] = Query(None),
    dealer_id: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Scope dealer_manager if no explicit filter provided
    eff_dealer = dealer_id or (current_user.dealer_id if current_user.role == "dealer_manager" else None)

    veh_q = _apply_vehicle_filters(db.query(Vehicle), model, eff_dealer)
    total_vehicles = veh_q.count()
    active_vehicles = veh_q.filter(Vehicle.status == "Active").count()

    veh_ids_subq = veh_q.with_entities(Vehicle.vehicle_id)

    risk_q = db.query(MLPrediction).filter(MLPrediction.vehicle_id.in_(veh_ids_subq))
    vehicles_at_risk = risk_q.filter(MLPrediction.risk_category.in_(["High Risk", "Critical"])).count()
    avg_health = float(risk_q.with_entities(func.coalesce(func.avg(MLPrediction.health_score), 82.0)).scalar() or 82.0)

    total_dealers = 1 if (eff_dealer and eff_dealer != "all") else (db.query(func.count(DimDealer.dealer_id)).scalar() or 0)

    srv_q = db.query(ServiceRecord).filter(ServiceRecord.vehicle_id.in_(veh_ids_subq))
    if date_from:
        srv_q = srv_q.filter(ServiceRecord.visit_date >= date_from)
    if date_to:
        srv_q = srv_q.filter(ServiceRecord.visit_date <= date_to)
    total_services = srv_q.count()

    wrn_q = db.query(WarrantyClaim).filter(WarrantyClaim.vehicle_id.in_(veh_ids_subq))
    if date_from:
        wrn_q = wrn_q.filter(WarrantyClaim.claim_date >= date_from)
    if date_to:
        wrn_q = wrn_q.filter(WarrantyClaim.claim_date <= date_to)
    total_warranty_cost = float(wrn_q.with_entities(func.coalesce(func.sum(WarrantyClaim.amount), 0.0)).scalar() or 0.0)

    prt_q = db.query(SparePart)
    if eff_dealer and eff_dealer != "all":
        prt_q = prt_q.filter(SparePart.dealer_id == eff_dealer)
    total_parts_demand = int(prt_q.with_entities(func.coalesce(func.sum(SparePart.estimated_monthly_demand), 0)).scalar() or 0)

    alert_q = db.query(Alert).filter(Alert.status != "Resolved", Alert.severity == "Critical")
    if eff_dealer and eff_dealer != "all":
        alert_q = alert_q.filter(Alert.dealer_id == eff_dealer)
    critical_alerts = alert_q.count()

    # Monthly trend: Service Visits vs Warranty Cost (last 12 months)
    srv_rows = srv_q.with_entities(ServiceRecord.visit_date, ServiceRecord.cost).all()
    wrn_rows = wrn_q.with_entities(WarrantyClaim.claim_date, WarrantyClaim.amount).all()

    monthly_map: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"month": "", "service_visits": 0, "service_cost": 0.0, "warranty_cost": 0.0, "warranty_claims": 0})
    for dt_val, cost_val in srv_rows:
        ym = dt_val.strftime("%Y-%m")
        monthly_map[ym]["month"] = ym
        monthly_map[ym]["service_visits"] += 1
        monthly_map[ym]["service_cost"] += float(cost_val)
    for dt_val, amt_val in wrn_rows:
        ym = dt_val.strftime("%Y-%m")
        monthly_map[ym]["month"] = ym
        monthly_map[ym]["warranty_claims"] += 1
        monthly_map[ym]["warranty_cost"] += float(amt_val)

    monthly_trends = sorted(monthly_map.values(), key=lambda x: x["month"])[-12:]
    for m in monthly_trends:
        m["service_cost"] = round(m["service_cost"], 2)
        m["warranty_cost"] = round(m["warranty_cost"], 2)

    # Risk distribution
    risk_counts = dict(
        risk_q.with_entities(MLPrediction.risk_category, func.count(MLPrediction.id))
        .group_by(MLPrediction.risk_category)
        .all()
    )

    # Top failing components (diagnostics)
    comp_failures = (
        db.query(DiagnosticEvent.component, func.count(DiagnosticEvent.diagnostic_id))
        .filter(DiagnosticEvent.vehicle_id.in_(veh_ids_subq))
        .group_by(DiagnosticEvent.component)
        .order_by(func.count(DiagnosticEvent.diagnostic_id).desc())
        .limit(8)
        .all()
    )

    models_list = [r[0] for r in db.query(Vehicle.model).distinct().order_by(Vehicle.model).all()]
    dealers_list = [{"dealer_id": d.dealer_id, "dealer_name": d.dealer_name} for d in db.query(DimDealer).order_by(DimDealer.dealer_id).limit(50).all()]

    return {
        "kpis": {
            "total_vehicles": total_vehicles,
            "active_vehicles": active_vehicles,
            "vehicles_at_risk": vehicles_at_risk,
            "total_dealers": total_dealers,
            "total_service_visits": total_services,
            "total_warranty_cost": round(total_warranty_cost, 2),
            "total_parts_demand": total_parts_demand,
            "critical_alerts": critical_alerts,
            "avg_health_score": round(avg_health, 1),
        },
        "monthly_trends": monthly_trends,
        "risk_distribution": [
            {"tier": k, "count": risk_counts.get(k, 0)}
            for k in ["Healthy", "Moderate Risk", "High Risk", "Critical"]
        ],
        "component_failures": [{"component": c, "count": cnt} for c, cnt in comp_failures],
        "filter_options": {"models": models_list, "dealers": dealers_list},
    }


@router.get("/api/diagnostics")
def get_diagnostics_analytics(
    severity: Optional[str] = Query(None),
    component: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(DiagnosticEvent)
    if severity and severity != "all":
        q = q.filter(DiagnosticEvent.severity == severity)
    if component and component != "all":
        q = q.filter(DiagnosticEvent.component == component)

    sev_dist = dict(
        db.query(DiagnosticEvent.severity, func.count(DiagnosticEvent.diagnostic_id))
        .group_by(DiagnosticEvent.severity)
        .all()
    )
    top_codes = (
        db.query(DiagnosticEvent.code, DiagnosticEvent.component, func.count(DiagnosticEvent.diagnostic_id))
        .group_by(DiagnosticEvent.code, DiagnosticEvent.component)
        .order_by(func.count(DiagnosticEvent.diagnostic_id).desc())
        .limit(10)
        .all()
    )
    comp_failures = (
        db.query(DiagnosticEvent.component, func.count(DiagnosticEvent.diagnostic_id))
        .group_by(DiagnosticEvent.component)
        .order_by(func.count(DiagnosticEvent.diagnostic_id).desc())
        .all()
    )
    recent_events = q.order_by(DiagnosticEvent.event_timestamp.desc()).limit(limit).all()
    recent_cases = db.query(ServiceCase).order_by(ServiceCase.created_at.desc()).limit(25).all()

    return {
        "total_diagnostics": db.query(func.count(DiagnosticEvent.diagnostic_id)).scalar() or 0,
        "severity_distribution": [{"severity": s, "count": sev_dist.get(s, 0)} for s in ["Critical", "High", "Medium", "Low"]],
        "top_codes": [{"code": c, "component": comp, "count": cnt} for c, comp, cnt in top_codes],
        "component_failures": [{"component": comp, "count": cnt} for comp, cnt in comp_failures],
        "recent_events": [
            {
                "diagnostic_id": e.diagnostic_id,
                "vehicle_id": e.vehicle_id,
                "timestamp": e.event_timestamp.isoformat(),
                "code": e.code,
                "component": e.component,
                "severity": e.severity,
                "description": e.description,
            }
            for e in recent_events
        ],
        "service_cases": [
            {
                "case_id": c.case_id,
                "vehicle_id": c.vehicle_id,
                "dealer_id": c.dealer_id,
                "diagnostic_code": c.diagnostic_code,
                "component": c.component,
                "priority": c.priority,
                "status": c.status,
                "recommended_action": c.recommended_action,
                "created_at": c.created_at.isoformat(),
            }
            for c in recent_cases
        ],
    }


@router.get("/api/service-analytics")
def get_service_analytics(
    model: Optional[str] = Query(None),
    dealer_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(ServiceRecord, Vehicle.model).join(Vehicle, ServiceRecord.vehicle_id == Vehicle.vehicle_id)
    if model and model != "all":
        q = q.filter(Vehicle.model == model)
    if dealer_id and dealer_id != "all":
        q = q.filter(ServiceRecord.dealer_id == dealer_id)

    rows = q.all()
    total_visits = len(rows)
    total_cost = sum(r.ServiceRecord.cost for r in rows) if rows else 0.0
    repeat_count = sum(1 for r in rows if r.ServiceRecord.repeat_visit)
    avg_turnaround = float(np.mean([r.ServiceRecord.turnaround_hours for r in rows])) if rows else 0.0
    total_vehicles = db.query(func.count(Vehicle.vehicle_id)).scalar() or 1

    monthly: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"month": "", "visits": 0, "total_cost": 0.0, "repeat_visits": 0})
    by_model: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"model": "", "visits": 0, "total_cost": 0.0, "repeat_visits": 0})
    by_issue: Dict[str, int] = defaultdict(int)

    for rec, m_name in rows:
        ym = rec.visit_date.strftime("%Y-%m")
        monthly[ym]["month"] = ym
        monthly[ym]["visits"] += 1
        monthly[ym]["total_cost"] += rec.cost
        monthly[ym]["repeat_visits"] += 1 if rec.repeat_visit else 0

        by_model[m_name]["model"] = m_name
        by_model[m_name]["visits"] += 1
        by_model[m_name]["total_cost"] += rec.cost
        by_model[m_name]["repeat_visits"] += 1 if rec.repeat_visit else 0

        by_issue[rec.issue] += 1

    return {
        "summary": {
            "total_visits": total_visits,
            "avg_services_per_vehicle": round(total_visits / max(1, total_vehicles), 2),
            "avg_service_cost": round(total_cost / max(1, total_visits), 2),
            "repeat_service_rate_pct": round(100.0 * repeat_count / max(1, total_visits), 2),
            "avg_turnaround_hours": round(avg_turnaround, 1),
        },
        "monthly_trends": sorted(monthly.values(), key=lambda x: x["month"])[-15:],
        "by_model": sorted(by_model.values(), key=lambda x: x["visits"], reverse=True),
        "common_issues": [{"issue": k, "count": v} for k, v in sorted(by_issue.items(), key=lambda x: x[1], reverse=True)[:10]],
        "insight": "Failure-driven visits account for elevated turnaround and repeat service rates; transitioning high-risk VINs to predictive scheduling reduces repeat visits.",
    }


@router.get("/api/warranty")
def get_warranty_analytics(
    component: Optional[str] = Query(None),
    anomaly_only: bool = Query(False),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(WarrantyClaim, Vehicle.model).join(Vehicle, WarrantyClaim.vehicle_id == Vehicle.vehicle_id)
    if component and component != "all":
        q = q.filter(WarrantyClaim.component == component)
    if anomaly_only:
        q = q.filter(WarrantyClaim.is_anomaly.is_(True))

    all_rows = q.all()
    total_claims = len(all_rows)
    total_spend = sum(r.WarrantyClaim.amount for r in all_rows)
    anomalies = [r.WarrantyClaim for r in all_rows if r.WarrantyClaim.is_anomaly]

    by_comp: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"component": "", "claims": 0, "total_amount": 0.0, "anomalies": 0})
    by_model: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"model": "", "claims": 0, "total_amount": 0.0})
    monthly: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"month": "", "claims": 0, "amount": 0.0, "anomalies": 0})

    for rec, m_name in all_rows:
        by_comp[rec.component]["component"] = rec.component
        by_comp[rec.component]["claims"] += 1
        by_comp[rec.component]["total_amount"] += rec.amount
        by_comp[rec.component]["anomalies"] += 1 if rec.is_anomaly else 0

        by_model[m_name]["model"] = m_name
        by_model[m_name]["claims"] += 1
        by_model[m_name]["total_amount"] += rec.amount

        ym = rec.claim_date.strftime("%Y-%m")
        monthly[ym]["month"] = ym
        monthly[ym]["claims"] += 1
        monthly[ym]["amount"] += rec.amount
        monthly[ym]["anomalies"] += 1 if rec.is_anomaly else 0

    high_cost_claims = sorted([r.WarrantyClaim for r in all_rows], key=lambda x: x.amount, reverse=True)[:limit]

    return {
        "summary": {
            "total_claims": total_claims,
            "total_warranty_usd": round(total_spend, 2),
            "avg_claim_usd": round(total_spend / max(1, total_claims), 2),
            "anomalous_claims": len(anomalies),
            "anomaly_spend_usd": round(sum(a.amount for a in anomalies), 2),
        },
        "by_component": sorted(
            [{**v, "total_amount": round(v["total_amount"], 2)} for v in by_comp.values()],
            key=lambda x: x["total_amount"],
            reverse=True,
        ),
        "by_model": sorted(
            [{**v, "total_amount": round(v["total_amount"], 2)} for v in by_model.values()],
            key=lambda x: x["total_amount"],
            reverse=True,
        ),
        "monthly_trends": sorted(
            [{**v, "amount": round(v["amount"], 2)} for v in monthly.values()],
            key=lambda x: x["month"],
        )[-15:],
        "high_cost_and_anomalies": [
            {
                "claim_id": c.claim_id,
                "vehicle_id": c.vehicle_id,
                "dealer_id": c.dealer_id,
                "component": c.component,
                "claim_date": c.claim_date.isoformat(),
                "amount": c.amount,
                "status": c.status,
                "is_anomaly": c.is_anomaly,
                "anomaly_reason": c.anomaly_reason,
            }
            for c in high_cost_claims
        ],
    }


@router.get("/api/dealers")
def list_dealers_performance(
    region: Optional[str] = Query(None),
    sort_by: str = Query("total_services"),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dealers_q = db.query(DimDealer)
    if region and region != "all":
        dealers_q = dealers_q.filter(DimDealer.region == region)
    dealers = dealers_q.all()

    srv_agg = {
        r[0]: {"services": r[1], "avg_cost": round(float(r[2]), 2), "avg_turnaround": round(float(r[3]), 1), "repeats": r[4]}
        for r in db.query(
            ServiceRecord.dealer_id,
            func.count(ServiceRecord.service_id),
            func.avg(ServiceRecord.cost),
            func.avg(ServiceRecord.turnaround_hours),
            func.sum(ServiceRecord.repeat_visit),
        )
        .group_by(ServiceRecord.dealer_id)
        .all()
    }
    wrn_agg = {
        r[0]: {"claims": r[1], "warranty_usd": round(float(r[2]), 2)}
        for r in db.query(WarrantyClaim.dealer_id, func.count(WarrantyClaim.claim_id), func.sum(WarrantyClaim.amount))
        .group_by(WarrantyClaim.dealer_id)
        .all()
    }

    items = []
    for d in dealers:
        s = srv_agg.get(d.dealer_id, {"services": 0, "avg_cost": 0.0, "avg_turnaround": 0.0, "repeats": 0})
        w = wrn_agg.get(d.dealer_id, {"claims": 0, "warranty_usd": 0.0})
        rep_rate = round(100.0 * (s["repeats"] or 0) / max(1, s["services"]), 1)
        items.append(
            {
                "dealer_id": d.dealer_id,
                "dealer_name": d.dealer_name,
                "region": d.region,
                "city": d.city,
                "tier": d.tier,
                "service_bays": d.service_bays,
                "rating": d.rating,
                "total_services": s["services"],
                "avg_service_cost": s["avg_cost"],
                "avg_turnaround_hours": s["avg_turnaround"],
                "repeat_rate_pct": rep_rate,
                "warranty_claims": w["claims"],
                "warranty_cost_usd": w["warranty_usd"],
            }
        )

    reverse = sort_by != "avg_turnaround_hours" and sort_by != "repeat_rate_pct"
    items.sort(key=lambda x: x.get(sort_by, x["total_services"]), reverse=reverse)
    for idx, it in enumerate(items, start=1):
        it["rank"] = idx

    return {"total": len(items), "items": items[:limit]}


@router.get("/api/dealers/{dealer_id}")
def get_dealer_detail(
    dealer_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dealer = db.query(DimDealer).filter(DimDealer.dealer_id == dealer_id).first()
    if not dealer:
        raise HTTPException(status_code=404, detail=f"Dealer {dealer_id} not found")

    vehicles_count = db.query(func.count(Vehicle.vehicle_id)).filter(Vehicle.dealer_id == dealer_id).scalar() or 0
    services = db.query(ServiceRecord).filter(ServiceRecord.dealer_id == dealer_id).order_by(ServiceRecord.visit_date.desc()).limit(20).all()
    parts = db.query(SparePart).filter(SparePart.dealer_id == dealer_id).all()
    warranty_total = float(
        db.query(func.coalesce(func.sum(WarrantyClaim.amount), 0.0))
        .filter(WarrantyClaim.dealer_id == dealer_id)
        .scalar()
        or 0.0
    )

    return {
        "dealer": {
            "dealer_id": dealer.dealer_id,
            "dealer_name": dealer.dealer_name,
            "region": dealer.region,
            "city": dealer.city,
            "tier": dealer.tier,
            "service_bays": dealer.service_bays,
            "sla_target_hours": dealer.sla_target_hours,
            "rating": dealer.rating,
            "assigned_vehicles": vehicles_count,
            "total_warranty_usd": round(warranty_total, 2),
        },
        "recent_services": [
            {
                "service_id": s.service_id,
                "vehicle_id": s.vehicle_id,
                "visit_date": s.visit_date.isoformat(),
                "issue": s.issue,
                "component": s.component,
                "cost": s.cost,
                "turnaround_hours": s.turnaround_hours,
            }
            for s in services
        ],
        "inventory": [
            {
                "part_id": p.part_id,
                "part_name": p.part_name,
                "stock": p.stock,
                "reorder_threshold": p.reorder_threshold,
                "estimated_monthly_demand": p.estimated_monthly_demand,
                "lead_time": p.lead_time,
                "is_low_stock": p.stock < p.reorder_threshold,
            }
            for p in parts
        ],
    }


@router.get("/api/parts-risk")
def get_parts_risk(
    dealer_id: Optional[str] = Query(None),
    low_stock_only: bool = Query(False),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(SparePart)
    eff_dealer = dealer_id or (current_user.dealer_id if current_user.role == "dealer_manager" else None)
    if eff_dealer and eff_dealer != "all":
        q = q.filter(SparePart.dealer_id == eff_dealer)
    if low_stock_only:
        q = q.filter(SparePart.stock < SparePart.reorder_threshold)

    parts = q.order_by((SparePart.reorder_threshold - SparePart.stock).desc()).all()
    total_stock = sum(p.stock for p in parts)
    total_demand = sum(p.estimated_monthly_demand for p in parts)
    low_count = sum(1 for p in parts if p.stock < p.reorder_threshold)

    by_comp: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"component": "", "stock": 0, "demand": 0, "low_stock_dealers": 0})
    items = []
    for p in parts:
        days_supply = round((p.stock / max(1, p.estimated_monthly_demand)) * 30.0, 1)
        shortage_gap = max(0, p.reorder_threshold - p.stock)
        rec_order = max(0, p.reorder_threshold * 2 - p.stock) if p.stock < p.reorder_threshold else 0
        by_comp[p.component]["component"] = p.component
        by_comp[p.component]["stock"] += p.stock
        by_comp[p.component]["demand"] += p.estimated_monthly_demand
        if p.stock < p.reorder_threshold:
            by_comp[p.component]["low_stock_dealers"] += 1

        items.append(
            {
                "part_id": p.part_id,
                "part_name": p.part_name,
                "component": p.component,
                "dealer_id": p.dealer_id,
                "stock": p.stock,
                "reorder_threshold": p.reorder_threshold,
                "estimated_monthly_demand": p.estimated_monthly_demand,
                "lead_time": p.lead_time,
                "unit_cost_usd": p.unit_cost_usd,
                "days_of_supply": days_supply,
                "shortage_gap": shortage_gap,
                "recommended_order_qty": rec_order,
                "is_low_stock": p.stock < p.reorder_threshold,
            }
        )

    return {
        "summary": {
            "total_skus": len(parts),
            "total_stock_units": total_stock,
            "total_monthly_demand": total_demand,
            "low_stock_count": low_count,
        },
        "by_component": list(by_comp.values()),
        "items": items[:limit],
    }


@router.get("/api/reports/export")
def export_report(
    format: str = Query("csv", pattern="^(csv|pdf)$"),
    report_type: str = Query("executive", pattern="^(executive|warranty|parts|risk)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "analyst", "dealer_manager", "service_engineer")),
):
    if format == "pdf":
        pdf_bytes = build_pdf_report(db, report_type=report_type)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=autocare_{report_type}_report.pdf"},
        )
    csv_text = build_csv_report(db, report_type=report_type)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=autocare_{report_type}_report.csv"},
    )
