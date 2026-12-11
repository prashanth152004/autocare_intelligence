"""Tests for FastAPI endpoints, JWT/RBAC authorization, reporting, and E2E alert workflow."""

from __future__ import annotations

from ml.train_models import train_all_models
from automation.decision_engine import run_all_automation_rules


def test_auth_and_rbac_enforcement(client, admin_headers, analyst_headers):
    # Unauthenticated request blocked
    assert client.get("/api/dashboard").status_code == 401

    # Analyst allowed on analytics & forecasts
    assert client.get("/api/dashboard", headers=analyst_headers).status_code == 200
    assert client.get("/api/forecasts", headers=analyst_headers).status_code == 200

    # Analyst forbidden on admin user management
    assert client.get("/api/admin/users", headers=analyst_headers).status_code == 403

    # Admin allowed on admin user management
    res = client.get("/api/admin/users", headers=admin_headers)
    assert res.status_code == 200
    assert len(res.json()) >= 4


def test_all_required_api_endpoints_and_e2e_workflow(client, admin_headers):
    train_all_models()
    run_all_automation_rules(notify=False)

    endpoints = [
        "/api/health",
        "/api/dashboard",
        "/api/vehicles/VEH-00001/health",
        "/api/dealers/DLR-001",
        "/api/failure-risk",
        "/api/warranty",
        "/api/parts-risk",
        "/api/events/live",
        "/api/alerts",
        "/api/forecasts",
        "/api/risk",
        "/api/data-quality",
        "/api/pipelines",
    ]
    for ep in endpoints:
        resp = client.get(ep, headers=admin_headers)
        assert resp.status_code == 200, f"{ep} failed: {resp.text}"

    # E2E: Simulate live critical telemetry + DTC -> check alert -> acknowledge -> verify audit history
    sim = client.post(
        "/api/events/simulate",
        headers=admin_headers,
        json={"count": 5, "inject_anomaly": True, "inject_critical_dtc": True, "vehicle_id": "VEH-00003"},
    )
    assert sim.status_code == 200
    assert sim.json()["events_simulated"] == 5

    alerts = client.get("/api/alerts?status=Open", headers=admin_headers).json()["items"]
    assert len(alerts) > 0
    target_id = alerts[0]["alert_id"]

    ack = client.post(
        f"/api/alerts/{target_id}/acknowledge",
        headers=admin_headers,
        json={"notes": "Acknowledged during E2E pytest"},
    )
    assert ack.status_code == 200
    assert ack.json()["new_status"] == "Acknowledged"

    hist = client.get(f"/api/alerts/{target_id}/history", headers=admin_headers).json()["history"]
    actions = [h["action"] for h in hist]
    assert "CREATED" in actions and "ACKNOWLEDGED" in actions

    # CSV and PDF Report Exports
    csv_r = client.get("/api/reports/export?format=csv&report_type=executive", headers=admin_headers)
    assert csv_r.status_code == 200
    assert "total_vehicles" in csv_r.text

    pdf_r = client.get("/api/reports/export?format=pdf&report_type=executive", headers=admin_headers)
    assert pdf_r.status_code == 200
    assert pdf_r.content[:4] == b"%PDF"
