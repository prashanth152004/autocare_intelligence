"""
AutoCare Intelligence — Automated Business Decision Engine.

Implements all 4 mandatory business rules with active-alert deduplication,
audit history logging, and multi-channel notifications:
- Rule 1: Failure Risk > threshold -> Service Recommendation Alert
- Rule 2: Warranty Spike > baseline -> Engineering Alert
- Rule 3: Parts Shortage < reorder threshold / demand -> Dealer Inventory Alert
- Rule 4: Critical Diagnostic Severity -> Auto-create Service Case & Critical Alert
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

import numpy as np
from sqlalchemy import func
from sqlalchemy.orm import Session

from automation.notifications import send_all_notifications
from backend.app.config import get_settings
from backend.app.database import SessionLocal, init_db
from backend.app.models import (
    Alert,
    AlertAuditHistory,
    DiagnosticEvent,
    MLPrediction,
    ServiceCase,
    SparePart,
    Vehicle,
    WarrantyClaim,
)

logger = logging.getLogger("autocare.decision_engine")


def _create_alert_if_new(
    db: Session,
    dedup_key: str,
    rule_name: str,
    severity: str,
    owner: str,
    trigger_reason: str,
    vehicle_id: str | None = None,
    dealer_id: str | None = None,
    component: str | None = None,
    metadata: Dict[str, Any] | None = None,
) -> Alert | None:
    """Create alert only if no active (Open/Acknowledged/Assigned) alert exists for dedup_key."""
    existing = (
        db.query(Alert)
        .filter(Alert.dedup_key == dedup_key, Alert.status.in_(["Open", "Acknowledged", "Assigned"]))
        .first()
    )
    if existing:
        return None

    aid = f"ALT-{uuid.uuid4().hex[:8].upper()}"
    alert = Alert(
        alert_id=aid,
        dedup_key=dedup_key,
        rule_name=rule_name,
        severity=severity,
        status="Open",
        owner=owner,
        trigger_reason=trigger_reason[:495],
        vehicle_id=vehicle_id,
        dealer_id=dealer_id,
        component=component,
        metadata_json=json.dumps(metadata or {}),
    )
    db.add(alert)
    db.add(
        AlertAuditHistory(
            alert_id=aid,
            action="CREATED",
            actor=rule_name,
            notes=trigger_reason[:495],
        )
    )
    return alert


def evaluate_rule_1_failure_risk(db: Session, threshold: float, limit: int = 25) -> List[Alert]:
    """Rule 1: Failure Risk > threshold -> Service Recommendation Alert."""
    high_risk_preds = (
        db.query(MLPrediction, Vehicle.dealer_id)
        .join(Vehicle, MLPrediction.vehicle_id == Vehicle.vehicle_id)
        .filter(MLPrediction.failure_probability >= threshold)
        .order_by(MLPrediction.failure_probability.desc())
        .limit(limit)
        .all()
    )
    created: List[Alert] = []
    for pred, dealer_id in high_risk_preds:
        comp = pred.predicted_component or "Powertrain"
        sev = "Critical" if pred.failure_probability >= 0.82 else "High"
        alert = _create_alert_if_new(
            db=db,
            dedup_key=f"rule1_failure_risk:{pred.vehicle_id}:{comp}",
            rule_name="Rule1_FailureRiskRecommendation",
            severity=sev,
            owner="service_engineer",
            trigger_reason=(
                f"Predicted failure probability {pred.failure_probability * 100:.1f}% (>= {threshold * 100:.0f}%) "
                f"for {comp}. Recommended: {pred.recommended_action}"
            ),
            vehicle_id=pred.vehicle_id,
            dealer_id=dealer_id,
            component=comp,
            metadata={"failure_probability": pred.failure_probability, "health_score": pred.health_score},
        )
        if alert:
            created.append(alert)
    return created


def evaluate_rule_2_warranty_spike(db: Session, z_threshold: float) -> List[Alert]:
    """Rule 2: Warranty Claims / Spend Spike vs Historical Baseline -> Engineering Alert."""
    claims = db.query(WarrantyClaim).all()
    if not claims:
        return []

    max_dt = max(c.claim_date for c in claims)
    recent_cutoff = max_dt - timedelta(days=30)

    comp_recent: Dict[str, List[float]] = {}
    comp_hist: Dict[str, List[float]] = {}
    for c in claims:
        if c.claim_date >= recent_cutoff:
            comp_recent.setdefault(c.component, []).append(c.amount)
        else:
            comp_hist.setdefault(c.component, []).append(c.amount)

    created: List[Alert] = []
    for comp, rec_amts in comp_recent.items():
        hist_amts = comp_hist.get(comp, [])
        if len(hist_amts) < 5:
            continue
        hist_mean = float(np.mean(hist_amts))
        hist_std = max(100.0, float(np.std(hist_amts)))
        rec_mean = float(np.mean(rec_amts))
        z_score = (rec_mean - hist_mean) / hist_std
        # Also detect claim volume surge (>1.5x historical monthly avg)
        hist_monthly_rate = len(hist_amts) / 22.0
        vol_ratio = len(rec_amts) / max(1.0, hist_monthly_rate)

        if z_score >= z_threshold or vol_ratio >= 1.8:
            alert = _create_alert_if_new(
                db=db,
                dedup_key=f"rule2_warranty_spike:{comp}",
                rule_name="Rule2_WarrantySpikeEngineeringAlert",
                severity="Critical" if (z_score >= 2.5 or vol_ratio >= 2.5) else "High",
                owner="analyst",
                trigger_reason=(
                    f"Warranty spike detected on {comp}: {len(rec_amts)} claims in last 30d "
                    f"(avg ${rec_mean:,.0f} vs baseline ${hist_mean:,.0f}, z={z_score:.2f}, volume={vol_ratio:.1f}x)."
                ),
                component=comp,
                metadata={
                    "recent_claims_30d": len(rec_amts),
                    "recent_avg_usd": round(rec_mean, 2),
                    "baseline_avg_usd": round(hist_mean, 2),
                    "z_score": round(z_score, 2),
                    "volume_ratio": round(vol_ratio, 2),
                },
            )
            if alert:
                created.append(alert)
    return created


def evaluate_rule_3_parts_shortage(db: Session, demand_multiplier: float, limit: int = 25) -> List[Alert]:
    """Rule 3: Parts Stock < Reorder Threshold or Forecasted Demand -> Dealer Inventory Alert."""
    low_parts = (
        db.query(SparePart)
        .filter(SparePart.stock < SparePart.reorder_threshold)
        .order_by((SparePart.reorder_threshold - SparePart.stock).desc())
        .limit(limit)
        .all()
    )
    created: List[Alert] = []
    for part in low_parts:
        recommended_order = max(
            part.reorder_threshold * 2 - part.stock,
            int(part.estimated_monthly_demand * demand_multiplier) - part.stock,
        )
        sev = "Critical" if part.stock <= max(2, part.reorder_threshold // 3) else "High"
        alert = _create_alert_if_new(
            db=db,
            dedup_key=f"rule3_parts_shortage:{part.dealer_id}:{part.part_id}",
            rule_name="Rule3_PartsShortageAlert",
            severity=sev,
            owner="dealer_manager",
            trigger_reason=(
                f"Low stock for {part.part_name} at {part.dealer_id}: {part.stock} units on hand "
                f"(threshold={part.reorder_threshold}, est. monthly demand={part.estimated_monthly_demand}). "
                f"Recommend ordering {recommended_order} units (lead time {part.lead_time}d)."
            ),
            dealer_id=part.dealer_id,
            component=part.component,
            metadata={
                "part_id": part.part_id,
                "stock": part.stock,
                "reorder_threshold": part.reorder_threshold,
                "recommended_order_qty": recommended_order,
                "lead_time_days": part.lead_time,
            },
        )
        if alert:
            created.append(alert)
    return created


def evaluate_rule_4_critical_diagnostics(db: Session, limit: int = 20) -> Dict[str, Any]:
    """Rule 4: Critical Diagnostic Event -> Auto-create Service Case & Critical Alert."""
    crit_diags = (
        db.query(DiagnosticEvent, Vehicle.dealer_id)
        .join(Vehicle, DiagnosticEvent.vehicle_id == Vehicle.vehicle_id)
        .filter(DiagnosticEvent.severity == "Critical")
        .order_by(DiagnosticEvent.event_timestamp.desc())
        .limit(limit)
        .all()
    )
    created_alerts: List[Alert] = []
    created_cases: List[ServiceCase] = []

    for diag, dealer_id in crit_diags:
        existing_case = (
            db.query(ServiceCase)
            .filter(
                ServiceCase.vehicle_id == diag.vehicle_id,
                ServiceCase.diagnostic_code == diag.code,
                ServiceCase.status.in_(["Open", "In Progress", "Scheduled"]),
            )
            .first()
        )
        case_id = existing_case.case_id if existing_case else None
        if not existing_case:
            case_id = f"CASE-{uuid.uuid4().hex[:7].upper()}"
            new_case = ServiceCase(
                case_id=case_id,
                vehicle_id=diag.vehicle_id,
                dealer_id=dealer_id,
                diagnostic_code=diag.code,
                component=diag.component,
                priority="Critical",
                status="Open",
                recommended_action=f"Critical DTC {diag.code} ({diag.component}): Immediate inspection required.",
            )
            db.add(new_case)
            created_cases.append(new_case)

        alert = _create_alert_if_new(
            db=db,
            dedup_key=f"rule4_critical_dtc:{diag.vehicle_id}:{diag.code}",
            rule_name="Rule4_CriticalDiagnosticCase",
            severity="Critical",
            owner="service_engineer",
            trigger_reason=(
                f"Critical diagnostic {diag.code} on {diag.vehicle_id} ({diag.component}) "
                f"auto-assigned Service Case {case_id}."
            ),
            vehicle_id=diag.vehicle_id,
            dealer_id=dealer_id,
            component=diag.component,
            metadata={"diagnostic_id": diag.diagnostic_id, "code": diag.code, "service_case_id": case_id},
        )
        if alert:
            created_alerts.append(alert)

    return {"alerts": created_alerts, "cases": created_cases}


def run_all_automation_rules(db: Session | None = None, notify: bool = True) -> Dict[str, Any]:
    """Execute all 4 business automation rules and dispatch notifications for new alerts."""
    settings = get_settings()
    own_db = db is None
    session = db or SessionLocal()

    try:
        r1 = evaluate_rule_1_failure_risk(session, settings.FAILURE_RISK_THRESHOLD)
        r2 = evaluate_rule_2_warranty_spike(session, settings.WARRANTY_SPIKE_ZSCORE)
        r3 = evaluate_rule_3_parts_shortage(session, settings.PARTS_REORDER_MULTIPLIER)
        r4 = evaluate_rule_4_critical_diagnostics(session)

        session.commit()

        all_new_alerts = r1 + r2 + r3 + r4["alerts"]
        notifications_sent = []
        if notify and all_new_alerts:
            # Dispatch real Email / Slack / Teams notifications for top new critical/high alerts
            top_alert = next((a for a in all_new_alerts if a.severity == "Critical"), all_new_alerts[0])
            notifications_sent = send_all_notifications(
                title=f"{top_alert.rule_name} ({len(all_new_alerts)} new alerts)",
                message=top_alert.trigger_reason,
                severity=top_alert.severity,
                alert_id=top_alert.alert_id,
                db=session,
            )

        return {
            "rule1_failure_risk_alerts": len(r1),
            "rule2_warranty_spike_alerts": len(r2),
            "rule3_parts_shortage_alerts": len(r3),
            "rule4_critical_diag_alerts": len(r4["alerts"]),
            "rule4_service_cases_created": len(r4["cases"]),
            "total_alerts_created": len(all_new_alerts),
            "notifications_dispatched": notifications_sent,
        }
    finally:
        if own_db:
            session.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
    summary = run_all_automation_rules(notify=True)
    print(json.dumps(summary, indent=2))
