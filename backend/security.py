from __future__ import annotations

import hashlib
import hmac
import base64
import json
import os
import secrets
import time
from dataclasses import dataclass
from typing import Optional

from fastapi import Header, HTTPException, Request
from sqlalchemy.orm import Session

from backend.database.db import AuditLog, SessionLocal, UserAccount


VALID_ROLES = {"CHW", "DOCTOR", "ADMIN"}


@dataclass
class CurrentUser:
    id: str
    name: str
    role: str
    facility: str | None = None
    district: str | None = None


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt, digest = stored_hash.split("$", 2)
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(check, digest)


def issue_token() -> str:
    now = int(time.time())
    payload = {"iat": now, "exp": now + 8 * 60 * 60, "nonce": secrets.token_urlsafe(16)}
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    secret = os.getenv("AAROGYA_TOKEN_SECRET", "dev-secret-change-before-production")
    sig = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def token_is_valid(token: str) -> bool:
    try:
        body, sig = token.rsplit(".", 1)
        secret = os.getenv("AAROGYA_TOKEN_SECRET", "dev-secret-change-before-production")
        expected = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return False
        padded = body + "=" * (-len(body) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode()))
        return int(payload.get("exp", 0)) >= int(time.time())
    except Exception:
        return False


def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> CurrentUser:
    db: Session = SessionLocal()
    try:
        token = None
        if authorization and authorization.lower().startswith("bearer "):
            token = authorization.split(" ", 1)[1].strip()
        if not token:
            raise HTTPException(status_code=401, detail="Missing bearer token")
        if not token_is_valid(token):
            raise HTTPException(status_code=401, detail="Expired or malformed token")
        user = db.query(UserAccount).filter(UserAccount.token == token, UserAccount.active == 1).first()
        if not user:
            raise HTTPException(status_code=401, detail="Invalid or expired token")
        return CurrentUser(
            id=user.id,
            name=user.name,
            role=user.role,
            facility=user.facility,
            district=user.district,
        )
    finally:
        db.close()


def require_role(user: CurrentUser, *roles: str) -> None:
    if user.role not in roles:
        raise HTTPException(status_code=403, detail="Insufficient role permissions")


def audit(db: Session, action: str, user: CurrentUser | None = None, **kwargs) -> None:
    db.add(AuditLog(
        actor_id=user.id if user else None,
        actor_role=user.role if user else None,
        action=action,
        resource_type=kwargs.get("resource_type"),
        resource_id=kwargs.get("resource_id"),
        details=kwargs.get("details"),
    ))
