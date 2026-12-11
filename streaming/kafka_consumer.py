"""
AutoCare Intelligence — Kafka Consumer Worker.

Consumes `vehicle-telemetry` and `vehicle-diagnostics` topics, validates,
deduplicates, writes to Bronze/Silver/Warehouse, emits alerts to `vehicle-alerts`,
and forwards malformed records to `vehicle-telemetry-dlq`.
"""

from __future__ import annotations

import json
import logging
import signal
import sys
from typing import Any, Dict

from backend.app.config import get_settings
from backend.app.database import init_db
from streaming.stream_processor import TelemetryStreamProcessor

logger = logging.getLogger("autocare.kafka_consumer")


def run_consumer(max_messages: int | None = None) -> None:
    from kafka import KafkaConsumer, KafkaProducer

    settings = get_settings()
    init_db()

    producer = KafkaProducer(
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS.split(","),
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        retries=3,
    )

    def send_dlq(raw_payload: Dict[str, Any], reason: str) -> None:
        producer.send(settings.KAFKA_TOPIC_DLQ, value={"reason": reason, "payload": raw_payload})

    def send_alert(alert_payload: Dict[str, Any]) -> None:
        producer.send(settings.KAFKA_TOPIC_ALERTS, value=alert_payload)

    processor = TelemetryStreamProcessor(on_dlq=send_dlq, on_alert=send_alert)

    consumer = KafkaConsumer(
        settings.KAFKA_TOPIC_TELEMETRY,
        settings.KAFKA_TOPIC_DIAGNOSTICS,
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS.split(","),
        group_id=settings.KAFKA_CONSUMER_GROUP,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        value_deserializer=lambda b: json.loads(b.decode("utf-8")),
        consumer_timeout_ms=15000 if max_messages is not None else -1,
    )

    running = True

    def _handle_sig(signum, frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, _handle_sig)
    signal.signal(signal.SIGTERM, _handle_sig)

    processed_count = 0
    logger.info("Kafka consumer subscribed to topics: %s, %s", settings.KAFKA_TOPIC_TELEMETRY, settings.KAFKA_TOPIC_DIAGNOSTICS)

    try:
        for msg in consumer:
            if not running:
                break
            if msg.topic == settings.KAFKA_TOPIC_TELEMETRY:
                processor.process_telemetry_event(msg.value, source="kafka_consumer")
            elif msg.topic == settings.KAFKA_TOPIC_DIAGNOSTICS:
                processor.process_diagnostic_event(msg.value)
            consumer.commit()
            processed_count += 1
            if processed_count % 25 == 0:
                logger.info("Consumer metrics: %s", processor.metrics)
            if max_messages is not None and processed_count >= max_messages:
                break
    finally:
        producer.flush()
        producer.close()
        consumer.close()
        logger.info("Kafka consumer stopped. Final metrics: %s", processor.metrics)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    run_consumer(max_messages=limit)
