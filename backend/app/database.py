"""SQLAlchemy database engine, session factory, and schema-portable initialization."""

from __future__ import annotations

import logging
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.config import get_settings

logger = logging.getLogger("autocare.database")


class Base(DeclarativeBase):
    pass


def _build_engine():
    settings = get_settings()
    if not settings.USE_SQLITE and settings.DATABASE_URL.startswith("postgresql"):
        try:
            pg_engine = create_engine(
                settings.DATABASE_URL,
                pool_pre_ping=True,
                pool_size=10,
                max_overflow=20,
                connect_args={"connect_timeout": 2},
            )
            with pg_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Connected to PostgreSQL warehouse: %s", settings.DATABASE_URL.split("@")[-1])
            return pg_engine, False
        except Exception as exc:
            logger.warning("PostgreSQL unavailable (%s); falling back to SQLite local database.", exc)

    sqlite_url = settings.SQLITE_FALLBACK_URL
    sqlite_engine = create_engine(
        sqlite_url,
        connect_args={"check_same_thread": False},
        execution_options={"schema_translate_map": {"oltp": None, "dw": None}},
    )
    logger.info("Connected to SQLite database: %s", sqlite_url)
    return sqlite_engine, True


engine, IS_SQLITE = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Create all schemas (PostgreSQL) and tables if they do not exist."""
    import backend.app.models  # noqa: F401

    if not IS_SQLITE:
        with engine.begin() as conn:
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS oltp"))
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS dw"))
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
