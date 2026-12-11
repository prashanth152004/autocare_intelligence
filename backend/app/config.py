"""Application configuration via pydantic-settings with safe defaults."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AutoCare Intelligence"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "postgresql+psycopg2://autocare:autocare_dev_pass@localhost:5432/autocare_dw"
    SQLITE_FALLBACK_URL: str = f"sqlite:///{BASE_DIR / 'autocare_local.db'}"
    USE_SQLITE: bool = False

    JWT_SECRET_KEY: str = "autocare-dev-secret-key-change-in-production-min-32-chars"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_TOPIC_TELEMETRY: str = "vehicle-telemetry"
    KAFKA_TOPIC_DIAGNOSTICS: str = "vehicle-diagnostics"
    KAFKA_TOPIC_ALERTS: str = "vehicle-alerts"
    KAFKA_TOPIC_DLQ: str = "vehicle-telemetry-dlq"
    KAFKA_CONSUMER_GROUP: str = "autocare-stream-processor"

    MINIO_ENDPOINT: str = "http://localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin123"
    MINIO_BUCKET_BRONZE: str = "autocare-bronze"
    LOCAL_LAKE_PATH: str = str(BASE_DIR / "data")

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "alerts@autocare-intelligence.local"
    ALERT_EMAIL_RECIPIENTS: str = "ops-team@autocare-intelligence.local"

    SLACK_WEBHOOK_URL: str = ""
    TEAMS_WEBHOOK_URL: str = ""

    FAILURE_RISK_THRESHOLD: float = 0.65
    WARRANTY_SPIKE_ZSCORE: float = 2.0
    PARTS_REORDER_MULTIPLIER: float = 1.25

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()
