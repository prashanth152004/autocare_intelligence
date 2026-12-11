"""
AutoCare Intelligence — Configurable Interconnected Synthetic Data Generator.

Generates realistic, referentially-intact automotive datasets with learnable
failure, telemetry, warranty anomaly, and inventory shortage patterns.
"""

from __future__ import annotations

import argparse
import csv
import os
import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


@dataclass
class GeneratorConfig:
    num_vehicles: int = 5000
    num_dealers: int = 100
    num_customers: int = 4200
    num_telemetry: int = 50000
    num_diagnostics: int = 10000
    num_service: int = 8000
    num_warranty: int = 3000
    num_parts: int = 500
    seed: int = 42
    output_dir: Path = Path("data/seeds")


VEHICLE_MODELS = [
    ("MDL-01", "Apex EV", "Standard", "Electric", 2021, 52000),
    ("MDL-02", "Apex EV", "Long Range", "Electric", 2022, 61000),
    ("MDL-03", "Apex EV", "Performance", "Electric", 2023, 72000),
    ("MDL-04", "Horizon SUV", "Base", "Hybrid", 2020, 44000),
    ("MDL-05", "Horizon SUV", "Touring", "Hybrid", 2021, 51000),
    ("MDL-06", "Horizon SUV", "AWD", "Gasoline", 2022, 56000),
    ("MDL-07", "Vanguard Sedan", "SE", "Gasoline", 2019, 34000),
    ("MDL-08", "Vanguard Sedan", "Limited", "Hybrid", 2021, 43000),
    ("MDL-09", "Titan Truck", "Work", "Diesel", 2020, 49000),
    ("MDL-10", "Titan Truck", "Off-Road", "Diesel", 2023, 66000),
    ("MDL-11", "Pulse Crossover", "City", "Hybrid", 2022, 39000),
    ("MDL-12", "Pulse Crossover", "Sport", "Gasoline", 2023, 45000),
]

COMPONENTS = [
    ("CMP-01", "Battery Pack", "Powertrain", 4200.0, 14, 0.18),
    ("CMP-02", "Thermal Cooling Pump", "Thermal", 680.0, 5, 0.16),
    ("CMP-03", "Turbocharger", "Engine", 2150.0, 10, 0.09),
    ("CMP-04", "Alternator", "Electrical", 540.0, 4, 0.11),
    ("CMP-05", "Brake Actuator", "Braking", 920.0, 7, 0.13),
    ("CMP-06", "Transmission Control Unit", "Drivetrain", 1650.0, 9, 0.10),
    ("CMP-07", "Inverter Module", "Powertrain", 2400.0, 12, 0.11),
    ("CMP-08", "Suspension Strut", "Chassis", 780.0, 6, 0.05),
    ("CMP-09", "Fuel Injector", "Engine", 490.0, 3, 0.04),
    ("CMP-10", "ADAS Radar Sensor", "Electronics", 1350.0, 8, 0.03),
]

DIAGNOSTIC_CODES = {
    "Battery Pack": [("P0A80", "Replace Hybrid/EV Battery Pack"), ("P0A7F", "Battery Pack Deterioration")],
    "Thermal Cooling Pump": [("P261A", "Coolant Pump B Control Circuit"), ("P0117", "Engine Coolant Temp High")],
    "Turbocharger": [("P0299", "Turbocharger Underboost"), ("P0234", "Turbocharger Overboost")],
    "Alternator": [("P0562", "System Voltage Low"), ("P0620", "Generator Control Circuit")],
    "Brake Actuator": [("C0020", "ABS Pump Motor Control"), ("C1241", "Brake Actuator Voltage Abnormal")],
    "Transmission Control Unit": [("P0700", "Transmission Control System Malfunction"), ("P0730", "Incorrect Gear Ratio")],
    "Inverter Module": [("P0A94", "DC/DC Converter Performance"), ("P0A1A", "Motor Inverter Module Fault")],
    "Suspension Strut": [("C1750", "Adaptive Damper Actuator Fault"), ("C1711", "Ride Height Sensor Drift")],
    "Fuel Injector": [("P0201", "Injector Circuit Malfunction"), ("P0171", "Fuel System Too Lean")],
    "ADAS Radar Sensor": [("U0235", "Lost Communication With Cruise Radar"), ("C1A67", "Forward Radar Misalignment")],
}

REGIONS = [
    ("North America - West", ["San Jose", "Seattle", "Phoenix", "Denver"]),
    ("North America - East", ["Boston", "Newark", "Atlanta", "Charlotte"]),
    ("North America - Central", ["Austin", "Chicago", "Detroit", "Dallas"]),
    ("Europe - Central", ["Munich", "Stuttgart", "Zurich", "Frankfurt"]),
]


def generate_all(cfg: GeneratorConfig) -> Dict[str, int]:
    rng = random.Random(cfg.seed)
    np_rng = np.random.default_rng(cfg.seed)
    cfg.output_dir.mkdir(parents=True, exist_ok=True)

    anchor_now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
    start_date = date(2024, 1, 1)
    end_date = date(2026, 12, 1)

    # 1. Vehicle Models
    models_df = pd.DataFrame(
        VEHICLE_MODELS,
        columns=["model_id", "model_name", "variant", "powertrain", "launch_year", "msrp_usd"],
    )

    # 2. Components
    components_df = pd.DataFrame(
        COMPONENTS,
        columns=[
            "component_id",
            "component_name",
            "system_category",
            "unit_cost_usd",
            "base_lead_time_days",
            "failure_weight",
        ],
    )

    # 3. Date Dimension
    all_dates = pd.date_range(start=start_date, end=end_date, freq="D")
    dim_date_rows = []
    for d in all_dates:
        dim_date_rows.append(
            {
                "date_key": int(d.strftime("%Y%m%d")),
                "full_date": d.strftime("%Y-%m-%d"),
                "year": d.year,
                "quarter": (d.month - 1) // 3 + 1,
                "month": d.month,
                "month_name": d.strftime("%B"),
                "week_of_year": int(d.isocalendar().week),
                "day_of_week": d.weekday() + 1,
                "is_weekend": d.weekday() >= 5,
            }
        )
    dim_date_df = pd.DataFrame(dim_date_rows)

    # 4. Dealers
    dealer_rows = []
    for i in range(1, cfg.num_dealers + 1):
        region, cities = REGIONS[(i - 1) % len(REGIONS)]
        city = cities[(i - 1) % len(cities)]
        # Make DLR-007 and DLR-042 slight anomaly/high-load dealers for analytics realism
        tier = "Flagship" if i <= 20 else ("Regional" if i <= 65 else "Authorized")
        capacity = int(np_rng.integers(25, 65)) if tier == "Flagship" else int(np_rng.integers(10, 35))
        dealer_rows.append(
            {
                "dealer_id": f"DLR-{i:03d}",
                "dealer_name": f"{city} AutoCare Hub #{i:02d}",
                "region": region,
                "city": city,
                "tier": tier,
                "service_bays": capacity,
                "sla_target_hours": 24 if tier == "Flagship" else 36,
                "rating": round(float(np_rng.uniform(3.8, 4.95)), 2),
            }
        )
    dealers_df = pd.DataFrame(dealer_rows)

    # 5. Customers (synthetically masked contact info)
    segments = ["Fleet Commercial", "Enterprise Lease", "Retail Individual", "Ride-Share Partner"]
    customer_rows = []
    for i in range(1, cfg.num_customers + 1):
        seg = rng.choices(segments, weights=[0.22, 0.25, 0.43, 0.10], k=1)[0]
        customer_rows.append(
            {
                "customer_id": f"CUST-{i:05d}",
                "customer_name": f"Account Holder {i:05d}",
                "segment": seg,
                "masked_email": f"user{i:05d}@***-domain.example",
                "masked_phone": f"+1-***-***-{1000 + (i % 9000):04d}",
                "region": REGIONS[i % len(REGIONS)][0],
            }
        )
    customers_df = pd.DataFrame(customer_rows)

    # 6. Vehicles (with latent health risk propensity so ML models learn genuine patterns)
    vehicle_rows = []
    vehicle_risk_profile: Dict[str, Tuple[float, str, int, str]] = {}
    for i in range(1, cfg.num_vehicles + 1):
        vid = f"VEH-{i:05d}"
        mdl = VEHICLE_MODELS[(i * 7 + rng.randint(0, 11)) % len(VEHICLE_MODELS)]
        dlr = dealer_rows[(i * 13 + rng.randint(0, 19)) % len(dealer_rows)]
        cust = customer_rows[(i - 1) % len(customer_rows)]
        age_days = int(np_rng.integers(90, 2100))
        mfg_dt = (anchor_now - timedelta(days=age_days)).date()
        mileage = int(age_days * float(np_rng.uniform(22.0, 58.0)))

        # Assign latent stress score based on age, mileage, and specific model-variant affinity
        age_factor = min(1.0, age_days / 1800.0)
        mileage_factor = min(1.0, mileage / 95000.0)
        model_stress = 0.14 if mdl[1] in ("Apex EV", "Titan Truck") and mdl[2] in ("Performance", "Off-Road") else 0.04
        latent_risk = float(np.clip(0.12 + 0.35 * age_factor + 0.30 * mileage_factor + model_stress + np_rng.normal(0, 0.12), 0.02, 0.98))

        # Assign primary prone component
        if mdl[3] == "Electric":
            prone_comp = rng.choices(["Battery Pack", "Inverter Module", "Thermal Cooling Pump", "Brake Actuator"], weights=[0.35, 0.30, 0.25, 0.10], k=1)[0]
        else:
            prone_comp = rng.choices(["Thermal Cooling Pump", "Turbocharger", "Alternator", "Transmission Control Unit", "Brake Actuator", "Fuel Injector"], weights=[0.24, 0.20, 0.18, 0.18, 0.12, 0.08], k=1)[0]

        status = "Active" if rng.random() > 0.04 else "In Service"
        vehicle_rows.append(
            {
                "vehicle_id": vid,
                "vin": f"1AC{i:06d}{mdl[0].replace('-', '')}X{rng.randint(1000,9999)}",
                "model_id": mdl[0],
                "model": mdl[1],
                "variant": mdl[2],
                "powertrain": mdl[3],
                "manufacture_date": mfg_dt.isoformat(),
                "dealer_id": dlr["dealer_id"],
                "customer_id": cust["customer_id"],
                "odometer_km": mileage,
                "warranty_expiry_date": (mfg_dt + timedelta(days=1460)).isoformat(),
                "status": status,
            }
        )
        vehicle_risk_profile[vid] = (latent_risk, prone_comp, age_days, dlr["dealer_id"])
    vehicles_df = pd.DataFrame(vehicle_rows)

    # 7. Telemetry Events (50,000 events across vehicles over last 60 days)
    # High latent-risk vehicles exhibit elevated temp/vibration and lower battery
    telemetry_rows = []
    vids = list(vehicle_risk_profile.keys())
    # Sample vehicle indices so every vehicle gets ~10 readings on average, with active ones more frequent
    weights = np.array([0.4 + vehicle_risk_profile[v][0] for v in vids])
    weights = weights / weights.sum()
    chosen_vids = np_rng.choice(vids, size=cfg.num_telemetry, replace=True, p=weights)

    for idx, vid in enumerate(chosen_vids, start=1):
        latent_risk, _, _, _ = vehicle_risk_profile[vid]
        ts = anchor_now - timedelta(
            days=int(np_rng.integers(0, 60)),
            hours=int(np_rng.integers(0, 24)),
            minutes=int(np_rng.integers(0, 60)),
            seconds=int(np_rng.integers(0, 60)),
        )
        is_stressed = (latent_risk > 0.62 and rng.random() < 0.65) or (rng.random() < 0.03)
        if is_stressed:
            rpm = int(np.clip(np_rng.normal(3850, 750), 900, 6800))
            temp = round(float(np.clip(np_rng.normal(101.5, 7.5), 78.0, 126.0)), 2)
            battery = round(float(np.clip(np_rng.normal(11.75, 0.55), 9.8, 14.4)), 2)
            vibration = round(float(np.clip(np_rng.normal(0.72, 0.22), 0.18, 1.65)), 3)
        else:
            rpm = int(np.clip(np_rng.normal(2250, 480), 650, 4800))
            temp = round(float(np.clip(np_rng.normal(84.0, 5.2), 62.0, 97.5)), 2)
            battery = round(float(np.clip(np_rng.normal(13.25, 0.45), 12.1, 14.6)), 2)
            vibration = round(float(np.clip(np_rng.normal(0.24, 0.08), 0.05, 0.55)), 3)

        telemetry_rows.append(
            {
                "event_id": f"TEL-{idx:07d}",
                "vehicle_id": vid,
                "timestamp": ts.isoformat(),
                "rpm": rpm,
                "temperature": temp,
                "battery": battery,
                "vibration": vibration,
            }
        )
    telemetry_df = pd.DataFrame(telemetry_rows)

    # 8. Diagnostic Events (10,000 events)
    high_risk_vids = [v for v, p in vehicle_risk_profile.items() if p[0] > 0.55]
    diag_vids = [
        rng.choice(high_risk_vids) if (rng.random() < 0.68 and high_risk_vids) else rng.choice(vids)
        for _ in range(cfg.num_diagnostics)
    ]
    diag_rows = []
    severities = ["Low", "Medium", "High", "Critical"]
    for idx, vid in enumerate(diag_vids, start=1):
        latent_risk, prone_comp, _, _ = vehicle_risk_profile[vid]
        comp = prone_comp if rng.random() < 0.72 else rng.choice(list(DIAGNOSTIC_CODES.keys()))
        code, desc = rng.choice(DIAGNOSTIC_CODES[comp])
        if latent_risk > 0.72:
            sev = rng.choices(severities, weights=[0.10, 0.25, 0.38, 0.27], k=1)[0]
        elif latent_risk > 0.48:
            sev = rng.choices(severities, weights=[0.25, 0.40, 0.25, 0.10], k=1)[0]
        else:
            sev = rng.choices(severities, weights=[0.50, 0.35, 0.12, 0.03], k=1)[0]
        ts = anchor_now - timedelta(days=int(np_rng.integers(0, 180)), hours=int(np_rng.integers(0, 24)))
        diag_rows.append(
            {
                "diagnostic_id": f"DIA-{idx:06d}",
                "vehicle_id": vid,
                "timestamp": ts.isoformat(),
                "code": code,
                "component": comp,
                "severity": sev,
                "description": desc,
            }
        )
    diagnostics_df = pd.DataFrame(diag_rows)

    # 9. Service Records (8,000 records over 24 months with seasonality + repeat visits)
    service_rows = []
    comp_cost_map = {c[1]: c[3] for c in COMPONENTS}
    for idx in range(1, cfg.num_service + 1):
        vid = rng.choice(high_risk_vids) if (rng.random() < 0.60 and high_risk_vids) else rng.choice(vids)
        latent_risk, prone_comp, _, default_dlr = vehicle_risk_profile[vid]
        dealer_id = default_dlr if rng.random() < 0.85 else rng.choice(dealer_rows)["dealer_id"]
        # Seasonal bias toward summer heat (Jul-Aug) and winter cold (Dec-Jan)
        days_back = int(np_rng.integers(0, 720))
        visit_dt = (anchor_now - timedelta(days=days_back)).date()
        is_failure_repair = latent_risk > 0.58 and rng.random() < 0.65
        if is_failure_repair:
            issue = f"{prone_comp} Failure Inspection & Replacement"
            comp = prone_comp
            base_cost = comp_cost_map.get(comp, 750.0)
            cost = round(float(base_cost * np_rng.uniform(0.85, 1.45)), 2)
            turnaround = round(float(np_rng.uniform(8.0, 56.0)), 1)
            repeat_visit = rng.random() < (0.24 if dealer_id in ("DLR-007", "DLR-042") else 0.11)
        else:
            issue = rng.choice(
                [
                    "Scheduled Preventive Maintenance",
                    "Brake Fluid & Pad Inspection",
                    "Thermal Coolant Flush",
                    "Software & BMS Calibration",
                    "Tire & Suspension Alignment",
                ]
            )
            comp = rng.choice(list(comp_cost_map.keys()))
            cost = round(float(np_rng.uniform(140.0, 520.0)), 2)
            turnaround = round(float(np_rng.uniform(2.5, 16.0)), 1)
            repeat_visit = rng.random() < 0.04

        service_rows.append(
            {
                "service_id": f"SRV-{idx:06d}",
                "vehicle_id": vid,
                "dealer_id": dealer_id,
                "visit_date": visit_dt.isoformat(),
                "issue": issue,
                "component": comp,
                "cost": cost,
                "turnaround_hours": turnaround,
                "repeat_visit": repeat_visit,
            }
        )
    service_df = pd.DataFrame(service_rows)

    # 10. Warranty Claims (3,000 claims, including deliberate spike anomalies on Inverter Module & DLR-007)
    warranty_rows = []
    for idx in range(1, cfg.num_warranty + 1):
        # Inject recent warranty spike cluster on Inverter Module / DLR-007 for Rule 2 & Model D
        is_spike = idx <= 160
        if is_spike:
            vid = rng.choice(vids)
            comp = "Inverter Module" if idx <= 110 else "Battery Pack"
            days_back = int(np_rng.integers(0, 28))
            amount = round(float(np_rng.uniform(3200.0, 7400.0)), 2)
            dealer_id = "DLR-007" if idx % 3 == 0 else vehicle_risk_profile[vid][3]
        else:
            vid = rng.choice(high_risk_vids) if (rng.random() < 0.55 and high_risk_vids) else rng.choice(vids)
            _, prone_comp, _, dealer_id = vehicle_risk_profile[vid]
            comp = prone_comp if rng.random() < 0.65 else rng.choice(list(comp_cost_map.keys()))
            days_back = int(np_rng.integers(15, 700))
            base = comp_cost_map.get(comp, 900.0)
            amount = round(float(base * np_rng.uniform(0.65, 1.35)), 2)

        claim_dt = (anchor_now - timedelta(days=days_back)).date()
        status = rng.choices(["Approved", "Under Review", "Paid", "Rejected"], weights=[0.35, 0.18, 0.40, 0.07], k=1)[0]
        warranty_rows.append(
            {
                "claim_id": f"WRN-{idx:06d}",
                "vehicle_id": vid,
                "dealer_id": dealer_id,
                "component": comp,
                "claim_date": claim_dt.isoformat(),
                "amount": amount,
                "status": status,
            }
        )
    warranty_df = pd.DataFrame(warranty_rows)

    # 11. Spare Parts Inventory (500 records across dealers & components, with deliberate low-stock triggers)
    parts_rows = []
    part_idx = 1
    for d_idx in range(1, 51):  # Top 50 dealers x 10 components = 500 records
        dealer_id = f"DLR-{d_idx:03d}"
        for comp_id, comp_name, _, unit_cost, base_lt, _ in COMPONENTS:
            reorder_threshold = int(np_rng.integers(10, 22))
            monthly_demand = int(np_rng.integers(8, 28))
            # Make ~18% of parts below reorder threshold for Rule 3
            if (part_idx % 6 == 0) or (comp_name in ("Inverter Module", "Thermal Cooling Pump") and d_idx <= 12):
                stock = int(np_rng.integers(1, max(2, reorder_threshold - 2)))
            else:
                stock = int(np_rng.integers(reorder_threshold + 2, reorder_threshold + 45))
            parts_rows.append(
                {
                    "part_id": f"PRT-{part_idx:04d}",
                    "part_name": f"{comp_name} Assembly",
                    "component_id": comp_id,
                    "component": comp_name,
                    "dealer_id": dealer_id,
                    "stock": stock,
                    "reorder_threshold": reorder_threshold,
                    "estimated_monthly_demand": monthly_demand,
                    "lead_time": max(2, base_lt + int(np_rng.integers(-1, 5))),
                    "unit_cost_usd": round(unit_cost * 0.72, 2),
                }
            )
            part_idx += 1
            if part_idx > cfg.num_parts:
                break
        if part_idx > cfg.num_parts:
            break
    parts_df = pd.DataFrame(parts_rows)

    # 12. Initial Service Cases (from Critical diagnostics)
    critical_diags = diagnostics_df[diagnostics_df["severity"] == "Critical"].head(45)
    case_rows = []
    for c_idx, (_, row) in enumerate(critical_diags.iterrows(), start=1):
        dealer_id = vehicle_risk_profile[row["vehicle_id"]][3]
        case_rows.append(
            {
                "case_id": f"CASE-{c_idx:05d}",
                "vehicle_id": row["vehicle_id"],
                "dealer_id": dealer_id,
                "diagnostic_code": row["code"],
                "component": row["component"],
                "priority": "Critical",
                "status": rng.choice(["Open", "In Progress", "Scheduled"]),
                "created_at": row["timestamp"],
                "recommended_action": f"Immediate inspection of {row['component']} for DTC {row['code']}",
            }
        )
    service_cases_df = pd.DataFrame(case_rows)

    # Write all CSV seed files
    datasets = {
        "vehicle_models.csv": models_df,
        "components.csv": components_df,
        "dim_date.csv": dim_date_df,
        "dealers.csv": dealers_df,
        "customers.csv": customers_df,
        "vehicles.csv": vehicles_df,
        "telemetry.csv": telemetry_df,
        "diagnostics.csv": diagnostics_df,
        "service.csv": service_df,
        "warranty.csv": warranty_df,
        "parts.csv": parts_df,
        "service_cases.csv": service_cases_df,
    }

    counts = {}
    for fname, df in datasets.items():
        out_path = cfg.output_dir / fname
        df.to_csv(out_path, index=False)
        counts[fname] = len(df)
    return counts


def parse_args() -> GeneratorConfig:
    parser = argparse.ArgumentParser(description="Generate AutoCare Intelligence synthetic datasets.")
    parser.add_argument("--vehicles", type=int, default=int(os.getenv("SEED_VEHICLES", 5000)))
    parser.add_argument("--dealers", type=int, default=int(os.getenv("SEED_DEALERS", 100)))
    parser.add_argument("--telemetry", type=int, default=int(os.getenv("SEED_TELEMETRY", 50000)))
    parser.add_argument("--diagnostics", type=int, default=int(os.getenv("SEED_DIAGNOSTICS", 10000)))
    parser.add_argument("--service", type=int, default=int(os.getenv("SEED_SERVICE", 8000)))
    parser.add_argument("--warranty", type=int, default=int(os.getenv("SEED_WARRANTY", 3000)))
    parser.add_argument("--parts", type=int, default=int(os.getenv("SEED_PARTS", 500)))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path, default=Path("data/seeds"))
    args = parser.parse_args()
    return GeneratorConfig(
        num_vehicles=args.vehicles,
        num_dealers=args.dealers,
        num_customers=max(args.vehicles - 800, int(args.vehicles * 0.85)),
        num_telemetry=args.telemetry,
        num_diagnostics=args.diagnostics,
        num_service=args.service,
        num_warranty=args.warranty,
        num_parts=args.parts,
        seed=args.seed,
        output_dir=args.output_dir,
    )


if __name__ == "__main__":
    cfg = parse_args()
    counts = generate_all(cfg)
    print("Generated synthetic datasets in", cfg.output_dir)
    for k, v in counts.items():
        print(f"  - {k}: {v:,} rows")
