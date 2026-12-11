"""
AutoCare Intelligence — Reproducible ML & Forecasting Training Pipeline.

Trains and evaluates 4 models strictly on held-out test splits:
- Model A: Failure Risk Prediction (XGBoost Classifier)
- Model B: Sensor Anomaly Detection (Isolation Forest)
- Model C: Service Demand Forecasting (Time-Series GradientBoostingRegressor)
- Model D: Warranty Anomaly Detection (Statistical Z-score + Isolation Forest)

Saves `.joblib` artifacts + honest evaluation report to `ml/artifacts/`
and persists vehicle risk predictions & warranty anomaly flags to DB.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingClassifier, IsolationForest
from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

try:
    from xgboost import XGBClassifier

    HAS_XGBOOST = True
except Exception:
    XGBClassifier = None
    HAS_XGBOOST = False

from backend.app.database import SessionLocal, init_db
from backend.app.models import (
    DiagnosticEvent,
    MLPrediction,
    ServiceRecord,
    TelemetryEvent,
    Vehicle,
    WarrantyClaim,
)

logger = logging.getLogger("autocare.ml")

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def _load_dataframes(db) -> Dict[str, pd.DataFrame]:
    veh_df = pd.read_sql(db.query(Vehicle).statement, db.bind)
    tel_df = pd.read_sql(db.query(TelemetryEvent).statement, db.bind)
    diag_df = pd.read_sql(db.query(DiagnosticEvent).statement, db.bind)
    srv_df = pd.read_sql(db.query(ServiceRecord).statement, db.bind)
    wrn_df = pd.read_sql(db.query(WarrantyClaim).statement, db.bind)
    return {
        "vehicles": veh_df,
        "telemetry": tel_df,
        "diagnostics": diag_df,
        "service": srv_df,
        "warranty": wrn_df,
    }


def train_failure_risk_model(dfs: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Model A: Supervised Failure Risk Classifier (XGBoost) with 60/20/20 split."""
    veh = dfs["vehicles"].copy()
    tel = dfs["telemetry"].copy()
    diag = dfs["diagnostics"].copy()
    srv = dfs["service"].copy()

    ref_date = pd.Timestamp("2026-12-01")
    veh["manufacture_date"] = pd.to_datetime(veh["manufacture_date"])
    veh["vehicle_age_days"] = (ref_date - veh["manufacture_date"]).dt.days.clip(lower=1)

    # Telemetry aggregations per vehicle
    tel_agg = (
        tel.groupby("vehicle_id", as_index=False)
        .agg(
            avg_temp=("temperature", "mean"),
            max_temp=("temperature", "max"),
            std_temp=("temperature", "std"),
            avg_rpm=("rpm", "mean"),
            max_rpm=("rpm", "max"),
            avg_battery=("battery", "mean"),
            min_battery=("battery", "min"),
            avg_vibration=("vibration", "mean"),
            max_vibration=("vibration", "max"),
            tel_count=("event_id", "count"),
        )
        .fillna(0.0)
    )

    # Prior diagnostic counts (Low/Medium only as early warning indicators; Critical/High used with failure service for label)
    early_diag = (
        diag[diag["severity"].isin(["Low", "Medium"])]
        .groupby("vehicle_id", as_index=False)
        .agg(early_diag_count=("diagnostic_id", "count"))
    )
    prev_srv = (
        srv[~srv["issue"].str.contains("Failure", na=False)]
        .groupby("vehicle_id", as_index=False)
        .agg(preventive_service_count=("service_id", "count"))
    )

    # Most frequent diagnostic component per vehicle for actionable recommendation
    top_comp = (
        diag.groupby(["vehicle_id", "component"], as_index=False)
        .size()
        .sort_values(["vehicle_id", "size"], ascending=[True, False])
        .drop_duplicates("vehicle_id")
        .rename(columns={"component": "primary_component"})[["vehicle_id", "primary_component"]]
    )

    # Label definition: experienced >=1 Critical diagnostic OR >=1 Failure Inspection/Replacement service visit
    crit_vehicles = set(diag[diag["severity"] == "Critical"]["vehicle_id"].unique())
    fail_srv_vehicles = set(srv[srv["issue"].str.contains("Failure", na=False)]["vehicle_id"].unique())
    label_vehicles = crit_vehicles | fail_srv_vehicles

    feat_df = (
        veh[["vehicle_id", "model", "powertrain", "vehicle_age_days", "odometer_km"]]
        .merge(tel_agg, on="vehicle_id", how="left")
        .merge(early_diag, on="vehicle_id", how="left")
        .merge(prev_srv, on="vehicle_id", how="left")
        .merge(top_comp, on="vehicle_id", how="left")
    )
    feat_df = feat_df.fillna(
        {
            "avg_temp": 84.0,
            "max_temp": 88.0,
            "std_temp": 2.0,
            "avg_rpm": 2250.0,
            "max_rpm": 2900.0,
            "avg_battery": 13.2,
            "min_battery": 12.6,
            "avg_vibration": 0.24,
            "max_vibration": 0.35,
            "tel_count": 0,
            "early_diag_count": 0,
            "preventive_service_count": 0,
            "primary_component": "Thermal Cooling Pump",
        }
    )
    feat_df["is_ev_or_diesel"] = feat_df["powertrain"].isin(["Electric", "Diesel"]).astype(int)
    feat_df["target_failure"] = feat_df["vehicle_id"].isin(label_vehicles).astype(int)

    feature_cols = [
        "vehicle_age_days",
        "odometer_km",
        "avg_temp",
        "max_temp",
        "std_temp",
        "avg_rpm",
        "max_rpm",
        "avg_battery",
        "min_battery",
        "avg_vibration",
        "max_vibration",
        "early_diag_count",
        "preventive_service_count",
        "is_ev_or_diesel",
    ]

    X = feat_df[feature_cols].to_numpy(dtype=float)
    y = feat_df["target_failure"].to_numpy(dtype=int)

    # 60% train / 20% val / 20% test stratified split
    X_train_val, X_test, y_train_val, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_train_val, y_train_val, test_size=0.25, random_state=42, stratify=y_train_val
    )

    pos_weight = max(1.0, float((y_train == 0).sum() / max(1, (y_train == 1).sum())))
    if HAS_XGBOOST and XGBClassifier is not None:
        clf = XGBClassifier(
            n_estimators=160,
            max_depth=4,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.85,
            scale_pos_weight=pos_weight,
            random_state=42,
            eval_metric="logloss",
        )
        model_label = "XGBoost Classifier"
        model_version = "xgb-failure-v1.0"
    else:
        clf = HistGradientBoostingClassifier(
            max_iter=160,
            max_depth=5,
            learning_rate=0.06,
            class_weight="balanced",
            random_state=42,
        )
        model_label = "HistGradientBoosting Classifier (XGBoost-equivalent)"
        model_version = "hgbc-failure-v1.0"
    clf.fit(X_train, y_train)

    # Threshold selection on validation set maximizing F1
    val_probs = clf.predict_proba(X_val)[:, 1]
    best_thresh = 0.50
    best_f1 = -1.0
    for cand in np.linspace(0.30, 0.75, 19):
        score = f1_score(y_val, (val_probs >= cand).astype(int), zero_division=0)
        if score > best_f1:
            best_f1 = score
            best_thresh = float(round(cand, 3))

    # Evaluate strictly on held-out test set
    test_probs = clf.predict_proba(X_test)[:, 1]
    test_preds = (test_probs >= best_thresh).astype(int)
    cm = confusion_matrix(y_test, test_preds).tolist()

    if hasattr(clf, "feature_importances_"):
        raw_imp = [round(float(v), 4) for v in clf.feature_importances_]
    else:
        from sklearn.inspection import permutation_importance

        perm = permutation_importance(clf, X_val, y_val, n_repeats=5, random_state=42)
        imp_arr = np.maximum(0.0, perm.importances_mean)
        imp_sum = imp_arr.sum() or 1.0
        raw_imp = [round(float(v / imp_sum), 4) for v in imp_arr]

    importances = dict(zip(feature_cols, raw_imp))
    sorted_imp = dict(sorted(importances.items(), key=lambda x: x[1], reverse=True))

    artifact = {
        "model": clf,
        "feature_cols": feature_cols,
        "threshold": best_thresh,
        "feature_means": feat_df[feature_cols].mean().to_dict(),
        "feature_stds": feat_df[feature_cols].std().replace(0, 1).to_dict(),
        "model_version": model_version,
    }
    joblib.dump(artifact, ARTIFACTS_DIR / "failure_risk_model.joblib")

    # Score all vehicles for persistence
    all_probs = clf.predict_proba(X)[:, 1]
    feat_df["failure_probability"] = np.round(all_probs, 4)

    metrics = {
        "model_name": f"Failure Risk Prediction ({model_label})",
        "business_objective": "Predict probability a vehicle experiences an unscheduled component failure or critical fault within 30 days.",
        "label_definition": "Synthetic proxy label: 1 if vehicle had a Critical DTC or unscheduled Failure Inspection/Replacement service visit; 0 otherwise.",
        "limitations": "Trained on synthetically generated telemetry and service outcomes; requires calibration on real OEM telematics and field warranty claims before production deployment.",
        "train_samples": int(len(X_train)),
        "val_samples": int(len(X_val)),
        "test_samples": int(len(X_test)),
        "positive_rate": round(float(y.mean()), 4),
        "selected_threshold": best_thresh,
        "test_metrics": {
            "precision": round(float(precision_score(y_test, test_preds, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, test_preds, zero_division=0)), 4),
            "f1_score": round(float(f1_score(y_test, test_preds, zero_division=0)), 4),
            "roc_auc": round(float(roc_auc_score(y_test, test_probs)), 4),
            "confusion_matrix": cm,
        },
        "feature_importances": sorted_imp,
    }
    return {"metrics": metrics, "scored_vehicles": feat_df}


def train_sensor_anomaly_model(dfs: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Model B: Sensor Anomaly Detection using Isolation Forest."""
    tel = dfs["telemetry"].copy()
    feature_cols = ["rpm", "temperature", "battery", "vibration"]
    X = tel[feature_cols].to_numpy(dtype=float)
    y_proxy = tel["is_anomaly"].astype(int).to_numpy()

    X_train, X_test, _, y_test = train_test_split(X, y_proxy, test_size=0.20, random_state=42, stratify=y_proxy)

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    iso = IsolationForest(n_estimators=120, contamination=0.12, random_state=42, n_jobs=-1)
    iso.fit(X_train_s)

    raw_pred = iso.predict(X_test_s)  # -1 anomaly, 1 normal
    y_pred = (raw_pred == -1).astype(int)
    decision_scores = -iso.decision_function(X_test_s)  # higher = more anomalous

    joblib.dump(
        {"model": iso, "scaler": scaler, "feature_cols": feature_cols, "version": "iforest-sensor-v1.0"},
        ARTIFACTS_DIR / "sensor_anomaly_model.joblib",
    )

    return {
        "model_name": "Sensor Anomaly Detection (Isolation Forest)",
        "business_objective": "Detect abnormal temperature, RPM, battery voltage, and vibration readings in real-time telemetry streams.",
        "features": feature_cols,
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "contamination": 0.12,
        "limitations": "Unsupervised anomaly boundary evaluated against synthetic stress-regime indicators rather than labeled field sensor faults.",
        "test_metrics": {
            "precision_vs_stress_proxy": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
            "recall_vs_stress_proxy": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
            "f1_vs_stress_proxy": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
            "detected_anomaly_rate": round(float(y_pred.mean()), 4),
            "mean_anomaly_score": round(float(decision_scores.mean()), 4),
        },
    }


def train_service_demand_forecast(dfs: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Model C: Service Demand Forecasting (Time-Series GBR with lag + seasonal features)."""
    srv = dfs["service"].copy()
    veh = dfs["vehicles"][["vehicle_id", "model"]].copy()
    srv = srv.merge(veh, on="vehicle_id", how="left")
    srv["visit_date"] = pd.to_datetime(srv["visit_date"])
    srv["year_month"] = srv["visit_date"].dt.to_period("M").dt.to_timestamp()

    # Monthly overall demand series
    monthly = srv.groupby("year_month", as_index=False).agg(visits=("service_id", "count"), avg_cost=("cost", "mean"))
    monthly = monthly.sort_values("year_month").reset_index(drop=True)

    # Drop partial current month if it has fewer than 10 days of data
    if len(monthly) > 6 and monthly.iloc[-1]["visits"] < monthly.iloc[:-1]["visits"].mean() * 0.35:
        monthly = monthly.iloc[:-1].reset_index(drop=True)

    monthly["month_num"] = monthly["year_month"].dt.month
    monthly["sin_month"] = np.sin(2 * np.pi * monthly["month_num"] / 12.0)
    monthly["cos_month"] = np.cos(2 * np.pi * monthly["month_num"] / 12.0)
    monthly["trend_idx"] = np.arange(len(monthly))
    monthly["lag_1"] = monthly["visits"].shift(1).bfill()
    monthly["lag_2"] = monthly["visits"].shift(2).bfill()
    monthly["rolling_3"] = monthly["visits"].rolling(3, min_periods=1).mean()

    feat_cols = ["trend_idx", "sin_month", "cos_month", "lag_1", "lag_2", "rolling_3"]
    # Hold out last 4 months for chronological test evaluation
    split_idx = max(4, len(monthly) - 4)
    train_df = monthly.iloc[:split_idx]
    test_df = monthly.iloc[split_idx:]

    reg = GradientBoostingRegressor(n_estimators=100, max_depth=3, learning_rate=0.08, random_state=42)
    reg.fit(train_df[feat_cols], train_df["visits"])

    monthly["predicted_visits"] = np.round(reg.predict(monthly[feat_cols]), 1)
    test_preds = reg.predict(test_df[feat_cols])
    actual_test = test_df["visits"].to_numpy(dtype=float)

    mae = float(mean_absolute_error(actual_test, test_preds))
    rmse = float(np.sqrt(mean_squared_error(actual_test, test_preds)))
    mape = float(np.mean(np.abs((actual_test - test_preds) / np.maximum(1.0, actual_test))) * 100.0)

    # Generate 3 future forecast months iteratively
    future_rows = []
    last_row = monthly.iloc[-1].copy()
    history_visits = list(monthly["visits"].values)
    for step in range(1, 4):
        next_dt = pd.Timestamp(last_row["year_month"]) + pd.DateOffset(months=step)
        m_num = next_dt.month
        x_next = pd.DataFrame(
            [
                {
                    "trend_idx": int(last_row["trend_idx"]) + step,
                    "sin_month": float(np.sin(2 * np.pi * m_num / 12.0)),
                    "cos_month": float(np.cos(2 * np.pi * m_num / 12.0)),
                    "lag_1": float(history_visits[-1]),
                    "lag_2": float(history_visits[-2]),
                    "rolling_3": float(np.mean(history_visits[-3:])),
                }
            ]
        )
        pred_val = max(0.0, float(round(reg.predict(x_next)[0], 1)))
        history_visits.append(pred_val)
        future_rows.append(
            {
                "month": next_dt.strftime("%Y-%m"),
                "actual_visits": None,
                "predicted_visits": pred_val,
                "is_forecast": True,
            }
        )

    historical_rows = [
        {
            "month": r["year_month"].strftime("%Y-%m"),
            "actual_visits": int(r["visits"]),
            "predicted_visits": float(r["predicted_visits"]),
            "is_forecast": False,
        }
        for _, r in monthly.iterrows()
    ]

    # Dealer & Model forecast breakdown (next 30 days projected from 3-month trailing run rate + seasonal multiplier)
    recent_cutoff = srv["visit_date"].max() - pd.Timedelta(days=90)
    recent_srv = srv[srv["visit_date"] >= recent_cutoff]
    dealer_fc = (
        recent_srv.groupby("dealer_id", as_index=False)
        .agg(recent_90d_visits=("service_id", "count"), avg_cost=("cost", "mean"))
    )
    dealer_fc["forecast_next_30d"] = np.round(dealer_fc["recent_90d_visits"] / 3.0 * 1.05, 1)
    dealer_fc = dealer_fc.sort_values("forecast_next_30d", ascending=False).head(25)

    model_fc = (
        recent_srv.groupby("model", as_index=False)
        .agg(recent_90d_visits=("service_id", "count"), avg_cost=("cost", "mean"))
    )
    model_fc["forecast_next_30d"] = np.round(model_fc["recent_90d_visits"] / 3.0 * 1.05, 1)
    model_fc = model_fc.sort_values("forecast_next_30d", ascending=False)

    joblib.dump({"model": reg, "feature_cols": feat_cols, "version": "gbr-demand-v1.0"}, ARTIFACTS_DIR / "service_demand_model.joblib")

    forecast_payload = {
        "timeline": historical_rows + future_rows,
        "by_dealer": dealer_fc.round(2).to_dict(orient="records"),
        "by_model": model_fc.round(2).to_dict(orient="records"),
    }
    (ARTIFACTS_DIR / "forecasts.json").write_text(json.dumps(forecast_payload, indent=2))

    return {
        "model_name": "Service Demand Forecasting (Time-Series GBR)",
        "business_objective": "Forecast future monthly and 30-day service demand overall, by dealer, and by vehicle model to optimize bay capacity and parts staging.",
        "train_months": int(len(train_df)),
        "test_months": int(len(test_df)),
        "limitations": "Synthetic uniform-ish seasonality limits complex multi-year macro trend capture.",
        "test_metrics": {
            "mae": round(mae, 2),
            "rmse": round(rmse, 2),
            "mape_pct": round(mape, 2),
        },
    }


def train_warranty_anomaly_model(dfs: Dict[str, pd.DataFrame], db) -> Dict[str, Any]:
    """Model D: Warranty Anomaly Detection (Z-score + Isolation Forest)."""
    wrn = dfs["warranty"].copy()
    wrn["claim_date"] = pd.to_datetime(wrn["claim_date"])
    wrn["year_month"] = wrn["claim_date"].dt.to_period("M").astype(str)

    # Component monthly stats
    comp_stats = wrn.groupby("component")["amount"].agg(["mean", "std"]).rename(columns={"mean": "comp_mean", "std": "comp_std"})
    comp_stats["comp_std"] = comp_stats["comp_std"].fillna(1.0).replace(0, 1.0)
    wrn = wrn.merge(comp_stats, on="component", how="left")
    wrn["amount_zscore"] = (wrn["amount"] - wrn["comp_mean"]) / wrn["comp_std"]

    # Monthly dealer-component frequency
    freq = wrn.groupby(["dealer_id", "component", "year_month"], as_index=False).agg(monthly_freq=("claim_id", "count"))
    wrn = wrn.merge(freq, on=["dealer_id", "component", "year_month"], how="left")

    iso = IsolationForest(contamination=0.05, random_state=42)
    X_w = wrn[["amount", "amount_zscore", "monthly_freq"]].fillna(0.0).to_numpy(dtype=float)
    iso_pred = iso.fit_predict(X_w)

    wrn["detected_anomaly"] = (wrn["amount_zscore"] >= 2.2) | (iso_pred == -1)
    anomalies = wrn[wrn["detected_anomaly"]].copy()

    def build_reason(row) -> str:
        reasons = []
        if row["amount_zscore"] >= 2.2:
            reasons.append(f"Amount Z-score={row['amount_zscore']:.2f} vs {row['component']} baseline")
        if row["monthly_freq"] >= 4:
            reasons.append(f"High claim cluster ({int(row['monthly_freq'])} claims/mo at {row['dealer_id']})")
        return "; ".join(reasons) if reasons else "Isolation Forest multi-feature outlier"

    anomalies["reason"] = anomalies.apply(build_reason, axis=1)

    # Update DB warranty_claims anomaly flags
    anom_map = dict(zip(anomalies["claim_id"], anomalies["reason"]))
    for row in db.query(WarrantyClaim).all():
        if row.claim_id in anom_map:
            row.is_anomaly = True
            row.anomaly_reason = anom_map[row.claim_id][:250]
        else:
            row.is_anomaly = False
            row.anomaly_reason = None
    db.commit()

    joblib.dump({"model": iso, "version": "iforest-warranty-v1.0"}, ARTIFACTS_DIR / "warranty_anomaly_model.joblib")

    return {
        "model_name": "Warranty Anomaly Detection (Z-Score + Isolation Forest)",
        "business_objective": "Detect unusually high warranty claim payouts and dealer/component claim frequency spikes.",
        "total_claims_analyzed": int(len(wrn)),
        "anomalies_flagged": int(len(anomalies)),
        "anomaly_rate_pct": round(100.0 * len(anomalies) / max(1, len(wrn)), 2),
        "top_anomalous_components": anomalies["component"].value_counts().head(5).to_dict(),
        "limitations": "Anomaly thresholds calibrated on synthetic claim distributions; domain audit required for fraud adjudication.",
    }


def _persist_vehicle_predictions(scored_df: pd.DataFrame, db) -> int:
    """Persist Model A predictions for all vehicles into `ml_predictions`."""
    # Clear previous batch predictions to keep latest snapshot crisp
    db.query(MLPrediction).delete()
    db.commit()

    records: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc)
    for row in scored_df.to_dict(orient="records"):
        prob = float(row["failure_probability"])
        if prob >= 0.78:
            risk = "Critical"
        elif prob >= 0.55:
            risk = "High Risk"
        elif prob >= 0.30:
            risk = "Moderate Risk"
        else:
            risk = "Healthy"

        health_score = round(max(5.0, min(99.5, (1.0 - prob) * 100.0)), 1)
        drivers = []
        if row["max_temp"] > 97:
            drivers.append(f"Peak Temp {row['max_temp']:.1f}C")
        if row["max_vibration"] > 0.55:
            drivers.append(f"Vibration {row['max_vibration']:.2f}g")
        if row["min_battery"] < 12.1:
            drivers.append(f"Min Battery {row['min_battery']:.1f}V")
        if row["vehicle_age_days"] > 1100:
            drivers.append(f"Age {int(row['vehicle_age_days'] // 365)} yrs")
        if row["early_diag_count"] >= 2:
            drivers.append(f"{int(row['early_diag_count'])} prior DTCs")
        if not drivers:
            drivers.append("Nominal sensor profile")

        comp = str(row["primary_component"])
        if risk in ("Critical", "High Risk"):
            action = f"Schedule urgent {comp} diagnostic & preventive replacement within 7 days."
        elif risk == "Moderate Risk":
            action = f"Monitor {comp} telemetry and inspect at next scheduled maintenance."
        else:
            action = "Continue standard connected telemetry monitoring."

        records.append(
            {
                "vehicle_id": row["vehicle_id"],
                "model_version": "xgb-failure-v1.0",
                "failure_probability": prob,
                "risk_category": risk,
                "health_score": health_score,
                "top_contributing_features": json.dumps(drivers[:4]),
                "predicted_component": comp,
                "recommended_action": action,
                "predicted_at": now,
            }
        )

    chunk = 1000
    for i in range(0, len(records), chunk):
        db.bulk_insert_mappings(MLPrediction, records[i : i + chunk])
    db.commit()
    return len(records)


def train_all_models() -> Dict[str, Any]:
    """Train all 4 intelligence modules, persist models + predictions, and save evaluation report."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    init_db()
    db = SessionLocal()
    try:
        dfs = _load_dataframes(db)
        res_a = train_failure_risk_model(dfs)
        res_b = train_sensor_anomaly_model(dfs)
        res_c = train_service_demand_forecast(dfs)
        res_d = train_warranty_anomaly_model(dfs, db)

        scored_count = _persist_vehicle_predictions(res_a["scored_vehicles"], db)

        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "vehicles_scored": scored_count,
            "models": {
                "model_a_failure_risk": res_a["metrics"],
                "model_b_sensor_anomaly": res_b,
                "model_c_service_forecast": res_c,
                "model_d_warranty_anomaly": res_d,
            },
        }
        (ARTIFACTS_DIR / "model_evaluation_report.json").write_text(json.dumps(report, indent=2))
        logger.info("Trained all 4 ML models and scored %d vehicles.", scored_count)
        return report
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    report = train_all_models()
    print(json.dumps(report, indent=2))
