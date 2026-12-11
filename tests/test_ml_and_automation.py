"""Tests for ML training/inference, forecasting, automation rules, and notification handling."""

from __future__ import annotations

from automation.decision_engine import run_all_automation_rules
from automation.notifications import send_all_notifications
from backend.app.database import SessionLocal
from backend.app.models import Alert, MLPrediction, NotificationLog
from ml.predict import load_evaluation_report, load_forecasts, score_sensor_reading
from ml.train_models import train_all_models


def test_ml_training_and_predictions():
    report = train_all_models()
    assert report["vehicles_scored"] == 120
    m_a = report["models"]["model_a_failure_risk"]["test_metrics"]
    assert 0.0 <= m_a["roc_auc"] <= 1.0
    assert "mae" in report["models"]["model_c_service_forecast"]["test_metrics"]

    loaded_report = load_evaluation_report()
    assert loaded_report["vehicles_scored"] == 120
    fc = load_forecasts()
    assert len(fc["timeline"]) > 3

    db = SessionLocal()
    try:
        assert db.query(MLPrediction).count() == 120
    finally:
        db.close()

    # Single sensor anomaly inference
    anom = score_sensor_reading(rpm=5400, temperature=112.0, battery=10.9, vibration=0.95)
    assert anom["is_anomaly"] is True


def test_automation_rules_and_deduplication():
    first = run_all_automation_rules(notify=True)
    assert first["total_alerts_created"] > 0

    # Running immediately again should not duplicate active alerts
    second = run_all_automation_rules(notify=False)
    assert second["total_alerts_created"] == 0

    db = SessionLocal()
    try:
        assert db.query(Alert).count() >= first["total_alerts_created"]
    finally:
        db.close()


def test_notifications_graceful_fallback_logged():
    res = send_all_notifications(title="Pytest Alert", message="Testing graceful fallback", severity="High")
    assert len(res) == 3
    db = SessionLocal()
    try:
        assert db.query(NotificationLog).count() >= 3
    finally:
        db.close()
