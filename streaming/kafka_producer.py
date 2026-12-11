"""
AutoCare Intelligence — Kafka Telemetry & Diagnostics Producer.

Generates continuous realistic vehicle telemetry and diagnostic events
and publishes them to Kafka topics (`vehicle-telemetry`, `vehicle-diagnostics`).
Can also push directly to the FastAPI ingest endpoint or run standalone.
"""

from __future__ import annotations

import argparse
import json
import logging
import random
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from backend.app.config import get_settings
from backend.app.database import SessionLocal
from backend.app.models import Vehicle

logger = logging.getLogger("autocare.kafka_producer")


def build_telemetry_event(vehicle_id: str, inject_anomaly: bool = False) -> Dict[str, Any]:
    if inject_anomaly:
        rpm = random.randint(4300, 6200)
        temp = round(random.uniform(102.0, 118.5), 2)
        battery = round(random.uniform(10.6, 11.7), 2)
        vibration = round(random.uniform(0.68, 1.35), 3)
    else:
        rpm = random.randint(1500, 3200)
        temp = round(random.uniform(76.0, 91.5), 2)
        battery = round(random.uniform(12.5, 14.1), 2)
        vibration = round(random.uniform(0.12, 0.36), 3)

    return {
        "event_id": f"TEL-LIVE-{uuid.uuid4().hex[:10].upper()}",
        "vehicle_id": vehicle_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "rpm": rpm,
        "temperature": temp,
        "battery": battery,
        "vibration": vibration,
    }


def build_diagnostic_event(vehicle_id: str, critical: bool = False) -> Dict[str, Any]:
    codes = [
        ("P0A80", "Battery Pack", "Replace Hybrid/EV Battery Pack"),
        ("P261A", "Thermal Cooling Pump", "Coolant Pump B Control Circuit"),
        ("P0A94", "Inverter Module", "DC/DC Converter Performance"),
        ("P0299", "Turbocharger", "Turbocharger Underboost"),
    ]
    code, comp, desc = random.choice(codes)
    return {
        "diagnostic_id": f"DIA-LIVE-{uuid.uuid4().hex[:8].upper()}",
        "vehicle_id": vehicle_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "code": code,
        "component": comp,
        "severity": "Critical" if critical else random.choice(["Low", "Medium", "High"]),
        "description": desc,
    }


def run_producer(count: int = 50, interval_sec: float = 0.5, anomaly_rate: float = 0.12) -> int:
    settings = get_settings()
    db = SessionLocal()
    try:
        vehicle_ids: List[str] = [r[0] for r in db.query(Vehicle.vehicle_id).limit(200).all()]
    finally:
        db.close()

    if not vehicle_ids:
        vehicle_ids = [f"VEH-{i:05d}" for i in range(1, 51)]

    from kafka import KafkaProducer

    producer = KafkaProducer(
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS.split(","),
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8"),
        acks="all",
        retries=3,
    )

    sent = 0
    try:
        for idx in range(count):
            vid = random.choice(vehicle_ids)
            is_anom = random.random() < anomaly_rate
            event = build_telemetry_event(vid, inject_anomaly=is_anom)
            producer.send(settings.KAFKA_TOPIC_TELEMETRY, key=vid, value=event)
            sent += 1

            if idx > 0 and idx % 15 == 0:
                diag = build_diagnostic_event(vid, critical=(random.random() < 0.35))
                producer.send(settings.KAFKA_TOPIC_DIAGNOSTICS, key=vid, value=diag)

            if interval_sec > 0:
                time.sleep(interval_sec)
        producer.flush()
        logger.info("Published %d telemetry events to Kafka topic %s", sent, settings.KAFKA_TOPIC_TELEMETRY)
    finally:
        producer.close()
    return sent


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="AutoCare Intelligence Kafka Telemetry Producer")
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument("--interval", type=float, default=0.5)
    parser.add_argument("--anomaly-rate", type=float, default=0.12)
    args = parser.parse_args()
    run_producer(count=args.count, interval_sec=args.interval, anomaly_rate=args.anomaly_rate)
