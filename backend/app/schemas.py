"""Pydantic v2 request & response schemas for AutoCare Intelligence API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    full_name: str
    role: str
    dealer_id: Optional[str] = None
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(..., min_length=5, max_length=120)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(..., pattern="^(admin|dealer_manager|service_engineer|analyst)$")
    dealer_id: Optional[str] = None


class UserUpdate(BaseModel):
    role: Optional[str] = Field(None, pattern="^(admin|dealer_manager|service_engineer|analyst)$")
    dealer_id: Optional[str] = None
    is_active: Optional[bool] = None


class AlertActionRequest(BaseModel):
    owner: Optional[str] = None
    notes: Optional[str] = Field(None, max_length=450)


class LiveEventSimulateRequest(BaseModel):
    count: int = Field(default=10, ge=1, le=100)
    inject_anomaly: bool = False
    inject_critical_dtc: bool = False
    vehicle_id: Optional[str] = None


class TelemetryIngestRequest(BaseModel):
    event_id: str
    vehicle_id: str
    timestamp: str
    rpm: int
    temperature: float
    battery: float
    vibration: float


class SettingUpdateRequest(BaseModel):
    settings: Dict[str, str]


class GenericMessage(BaseModel):
    status: str
    message: str
    data: Optional[Dict[str, Any]] = None
