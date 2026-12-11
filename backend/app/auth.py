"""Authentication, password hashing, JWT tokens, and RBAC dependencies."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable, List

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.database import SessionLocal, get_db
from backend.app.models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

ALL_ROLES = ("admin", "dealer_manager", "service_engineer", "analyst")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user: User) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": user.username,
        "role": user.role,
        "dealer_id": user.dealer_id,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    settings = get_settings()
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        username: str | None = payload.get("sub")
        if not username:
            raise credentials_exc
    except jwt.PyJWTError:
        raise credentials_exc

    user = db.query(User).filter(User.username == username, User.is_active.is_(True)).first()
    if not user:
        raise credentials_exc
    return user


def require_roles(*allowed_roles: str) -> Callable:
    """FastAPI dependency enforcing role-based access control."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' lacks permission. Required: {list(allowed_roles)}",
            )
        return current_user

    return _checker


def seed_demo_users(db: Session | None = None) -> int:
    """Create the 4 demo accounts (one per RBAC role) if missing."""
    own_db = db is None
    session = db or SessionLocal()
    demo_accounts = [
        ("admin", "admin@autocare.local", "Elena Vance (System Admin)", "Admin@AutoCare2026", "admin", None),
        ("dealer_mgr", "dealer@autocare.local", "Marcus Chen (Dealer Manager)", "Dealer@AutoCare2026", "dealer_manager", "DLR-001"),
        ("engineer", "engineer@autocare.local", "Priya Nair (Service Engineer)", "Engineer@AutoCare2026", "service_engineer", None),
        ("analyst", "analyst@autocare.local", "David Kim (Lead Analyst)", "Analyst@AutoCare2026", "analyst", None),
    ]
    created = 0
    try:
        for uname, email, full_name, pwd, role, dlr_id in demo_accounts:
            if not session.query(User).filter(User.username == uname).first():
                session.add(
                    User(
                        username=uname,
                        email=email,
                        full_name=full_name,
                        hashed_password=hash_password(pwd),
                        role=role,
                        dealer_id=dlr_id,
                        is_active=True,
                    )
                )
                created += 1
        session.commit()
        return created
    finally:
        if own_db:
            session.close()
