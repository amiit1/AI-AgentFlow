from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
from typing import Any

from bson import ObjectId
from fastapi import Depends, HTTPException, Request, status

from config.settings import get_settings
from services.mongo import get_database, now_utc, serialize_doc

HASH_ITERATIONS = 390_000


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + padding).encode("ascii"))


def hash_password(password: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, HASH_ITERATIONS
    )
    return (
        f"pbkdf2_sha256${HASH_ITERATIONS}$"
        f"{base64.b64encode(salt).decode('ascii')}$"
        f"{base64.b64encode(digest).decode('ascii')}"
    )


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against the stored PBKDF2 hash."""
    try:
        scheme, iterations, salt_b64, digest_b64 = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, int(iterations)
        )
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_access_token(user_id: str, email: str) -> str:
    """Create a compact HS256 bearer token."""
    settings = get_settings()
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {"sub": user_id, "email": email, "exp": int(expires_at.timestamp())}
    signing_input = ".".join(
        [
            _b64url_encode(json.dumps(header, separators=(",", ":")).encode()),
            _b64url_encode(json.dumps(payload, separators=(",", ":")).encode()),
        ]
    )
    signature = hmac.new(
        settings.jwt_secret.encode("utf-8"),
        signing_input.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{signing_input}.{_b64url_encode(signature)}"


def decode_access_token(token: str) -> dict[str, Any]:
    """Verify and decode an HS256 bearer token."""
    settings = get_settings()
    try:
        header_b64, payload_b64, signature_b64 = token.split(".", 2)
        signing_input = f"{header_b64}.{payload_b64}"
        expected = hmac.new(
            settings.jwt_secret.encode("utf-8"),
            signing_input.encode("ascii"),
            hashlib.sha256,
        ).digest()
        actual = _b64url_decode(signature_b64)
        if not hmac.compare_digest(actual, expected):
            raise ValueError("Invalid signature")

        payload = json.loads(_b64url_decode(payload_b64))
        if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
            raise ValueError("Token expired")
        return payload
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc


def register_user(email: str, password: str) -> dict[str, Any]:
    """Create a user and matching patient profile."""
    normalized_email = email.strip().lower()
    if not normalized_email or len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email and an 8+ character password are required",
        )

    db = get_database()
    user_doc = {
        "email": normalized_email,
        "hashed_password": hash_password(password),
        "is_active": True,
        "created_at": now_utc(),
        "updated_at": now_utc(),
    }
    try:
        result = db.users.insert_one(user_doc)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from exc

    user_id = str(result.inserted_id)
    db.patients.update_one(
        {"user_id": user_id},
        {
            "$setOnInsert": {
                "user_id": user_id,
                "email": normalized_email,
                "history": [],
                "created_at": now_utc(),
            },
            "$set": {"updated_at": now_utc()},
        },
        upsert=True,
    )
    user_doc["_id"] = result.inserted_id
    return user_doc


def authenticate_user(email: str, password: str) -> dict[str, Any] | None:
    """Return a user document when credentials are valid."""
    db = get_database()
    user = db.users.find_one({"email": email.strip().lower(), "is_active": True})
    if not user or not verify_password(password, user.get("hashed_password", "")):
        return None
    return user


def public_user(user: dict[str, Any]) -> dict[str, Any]:
    """Return a JSON-safe user without sensitive fields."""
    data = serialize_doc(user) or {}
    data.pop("hashed_password", None)
    return data


def get_current_user(request: Request) -> dict[str, Any]:
    """FastAPI dependency returning the authenticated Mongo user."""
    auth_header = request.headers.get("authorization", "")
    if not auth_header.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    payload = decode_access_token(auth_header.split(" ", 1)[1].strip())
    user_id = payload.get("sub")
    db = get_database()
    if not ObjectId.is_valid(str(user_id)):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user",
        )
    user = db.users.find_one({"_id": ObjectId(str(user_id))})
    if not user or not user.get("is_active", False):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    return user


CurrentUser = Depends(get_current_user)
