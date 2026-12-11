"""Inference utilities for trained AutoCare Intelligence ML models."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

import joblib
import numpy as np

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


@lru_cache()
def load_failure_artifact() -> Dict[str, Any] | None:
    p = ARTIFACTS_DIR / "failure_risk_model.joblib"
    return joblib.load(p) if p.exists() else None


@lru_cache()
def load_sensor_artifact() -> Dict[str, Any] | None:
    p = ARTIFACTS_DIR / "sensor_anomaly_model.joblib"
    return joblib.load(p) if p.exists() else None


def score_sensor_reading(rpm: int, temperature: float, battery: float, vibration: float) -> Dict[str, Any]:
    """Score a single telemetry reading with trained Isolation Forest."""
    art = load_sensor_artifact()
    if art is None:
        is_anom = temperature > 99.0 or vibration > 0.62 or battery < 11.8
        return {"is_anomaly": is_anom, "anomaly_score": 0.75 if is_anom else 0.1, "source": "threshold_fallback"}

    X = np.array([[float(rpm), float(temperature), float(battery), float(vibration)]])
    X_s = art["scaler"].transform(X)
    pred = int(art["model"].predict(X_s)[0])
    raw_score = float(-art["model"].decision_function(X_s)[0])
    norm_score = round(float(np.clip((raw_score + 0.25) / 0.55, 0.0, 1.0)), 4)

    abnormal_sensor = None
    if temperature > 99.0:
        abnormal_sensor = "temperature"
    elif vibration > 0.62:
        abnormal_sensor = "vibration"
    elif battery < 11.8:
        abnormal_sensor = "battery"
    elif rpm > 4800:
        abnormal_sensor = "rpm"

    return {
        "is_anomaly": bool(pred == -1 or abnormal_sensor is not None),
        "anomaly_score": norm_score,
        "abnormal_sensor": abnormal_sensor,
        "model_version": art["version"],
    }


def load_evaluation_report() -> Dict[str, Any]:
    p = ARTIFACTS_DIR / "model_evaluation_report.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text())


def load_forecasts() -> Dict[str, Any]:
    p = ARTIFACTS_DIR / "forecasts.json"
    if not p.exists():
        return {"timeline": [], "by_dealer": [], "by_model": []}
    return json.loads(p.read_text())
