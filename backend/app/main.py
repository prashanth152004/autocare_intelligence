"""AutoCare Intelligence — FastAPI Application Entrypoint."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from backend.app.auth import seed_demo_users
from backend.app.config import get_settings
from backend.app.database import IS_SQLITE, SessionLocal, init_db
from backend.app.models import Vehicle
from backend.app.routers import analytics, auth_admin, streaming_ops, vehicles_ml

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("autocare.api")

limiter = Limiter(key_func=get_remote_address, default_limits=["200/minute"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_demo_users(db)
        veh_count = db.query(Vehicle).count()
        logger.info("AutoCare Intelligence API ready (sqlite=%s, vehicles=%d)", IS_SQLITE, veh_count)
    finally:
        db.close()
    yield


settings = get_settings()
app = FastAPI(
    title=settings.APP_NAME,
    description="Enterprise-Grade Connected Vehicle & Predictive Maintenance Analytics Platform API",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    logger.info("%s %s -> %d (%.1f ms)", request.method, request.url.path, response.status_code, elapsed_ms)
    return response


@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "database_mode": "sqlite" if IS_SQLITE else "postgresql",
    }


app.include_router(auth_admin.router)
app.include_router(analytics.router)
app.include_router(vehicles_ml.router)
app.include_router(streaming_ops.router)
