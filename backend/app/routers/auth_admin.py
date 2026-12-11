"""Authentication & Administration Router (JWT, RBAC Users, System Settings, Notification Logs)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend.app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.models import NotificationLog, SystemSetting, User
from backend.app.schemas import (
    LoginRequest,
    SettingUpdateRequest,
    TokenResponse,
    UserCreate,
    UserOut,
    UserUpdate,
)

router = APIRouter(tags=["Authentication & Administration"])


@router.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    settings = get_settings()
    token = create_access_token(user)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserOut.model_validate(user),
    )


@router.get("/api/auth/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.post("/api/auth/logout")
def logout(current_user: User = Depends(get_current_user)):
    return {"status": "ok", "message": f"User {current_user.username} logged out"}


@router.get("/api/admin/users", response_model=List[UserOut])
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    return [UserOut.model_validate(u) for u in db.query(User).order_by(User.id.asc()).all()]


@router.post("/api/admin/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    if db.query(User).filter((User.username == payload.username) | (User.email == payload.email)).first():
        raise HTTPException(status_code=400, detail="Username or email already exists")
    user = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        dealer_id=payload.dealer_id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.patch("/api/admin/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if payload.role is not None:
        user.role = payload.role
    if payload.dealer_id is not None:
        user.dealer_id = payload.dealer_id
    if payload.is_active is not None:
        user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/api/admin/settings")
def get_system_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = get_settings()
    defaults = {
        "FAILURE_RISK_THRESHOLD": str(cfg.FAILURE_RISK_THRESHOLD),
        "WARRANTY_SPIKE_ZSCORE": str(cfg.WARRANTY_SPIKE_ZSCORE),
        "PARTS_REORDER_MULTIPLIER": str(cfg.PARTS_REORDER_MULTIPLIER),
        "KAFKA_TOPIC_TELEMETRY": cfg.KAFKA_TOPIC_TELEMETRY,
        "SMTP_CONFIGURED": str(bool(cfg.SMTP_HOST)),
        "SLACK_CONFIGURED": str(bool(cfg.SLACK_WEBHOOK_URL)),
        "TEAMS_CONFIGURED": str(bool(cfg.TEAMS_WEBHOOK_URL)),
    }
    stored = {s.key: s.value for s in db.query(SystemSetting).all()}
    defaults.update(stored)
    return {"settings": defaults}


@router.put("/api/admin/settings")
def update_system_settings(
    payload: SettingUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    for k, v in payload.settings.items():
        row = db.query(SystemSetting).filter(SystemSetting.key == k).first()
        if row:
            row.value = str(v)
            row.updated_by = current_user.username
        else:
            db.add(SystemSetting(key=k, value=str(v), updated_by=current_user.username))
    db.commit()
    return {"status": "ok", "updated": list(payload.settings.keys())}


@router.get("/api/admin/notifications")
def list_notification_logs(
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(NotificationLog).order_by(NotificationLog.sent_at.desc()).limit(limit).all()
    return {
        "items": [
            {
                "id": r.id,
                "alert_id": r.alert_id,
                "channel": r.channel,
                "recipient": r.recipient,
                "status": r.status,
                "payload_summary": r.payload_summary,
                "error_message": r.error_message,
                "sent_at": r.sent_at.isoformat(),
            }
            for r in rows
        ]
    }
