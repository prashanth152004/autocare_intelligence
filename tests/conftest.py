"""Shared pytest fixtures using an isolated temporary SQLite warehouse database."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

# Force isolated test SQLite DB before importing backend modules
_TEST_DIR = tempfile.mkdtemp(prefix="autocare_test_")
os.environ["USE_SQLITE"] = "true"
os.environ["SQLITE_FALLBACK_URL"] = f"sqlite:///{_TEST_DIR}/test_autocare.db"
os.environ["LOCAL_LAKE_PATH"] = f"{_TEST_DIR}/lake"

from fastapi.testclient import TestClient  # noqa: E402
from backend.app.auth import seed_demo_users  # noqa: E402
from backend.app.database import SessionLocal, init_db  # noqa: E402
from backend.app.main import app  # noqa: E402
from data.generator.generate_datasets import GeneratorConfig, generate_all  # noqa: E402
from streaming.lakehouse import run_seed_to_lake_and_warehouse  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def bootstrap_test_warehouse():
    """Generate a compact interconnected test dataset and load Bronze/Silver/DW once per session."""
    seeds_dir = Path(_TEST_DIR) / "lake" / "seeds"
    cfg = GeneratorConfig(
        num_vehicles=120,
        num_dealers=10,
        num_customers=100,
        num_telemetry=1200,
        num_diagnostics=250,
        num_service=320,
        num_warranty=140,
        num_parts=80,
        seed=99,
        output_dir=seeds_dir,
    )
    generate_all(cfg)
    init_db()
    run_seed_to_lake_and_warehouse(seeds_dir=seeds_dir)
    db = SessionLocal()
    try:
        seed_demo_users(db)
    finally:
        db.close()
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def admin_headers(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "Admin@AutoCare2026"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def analyst_headers(client):
    r = client.post("/api/auth/login", json={"username": "analyst", "password": "Analyst@AutoCare2026"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
