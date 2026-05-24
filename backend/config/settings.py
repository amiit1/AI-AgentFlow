from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path
from dotenv import load_dotenv

@dataclass(frozen=True)
class Settings:
    """Validated configuration values loaded from environment variables."""

    google_api_key: str
    n8n_webhook_secret: str | None
    mongodb_uri: str
    mongodb_db: str
    jwt_secret: str
    access_token_expire_minutes: int
    smtp_host: str | None
    smtp_port: int
    smtp_username: str | None
    smtp_password: str | None
    smtp_from_email: str | None
    smtp_from_name: str
    smtp_use_tls: bool
    default_doctor_name: str
    clinic_timezone: str
    clinic_open_hour: int
    clinic_close_hour: int
    clinic_slot_minutes: int


def _load_env() -> dict[str, str]:
    """Load environment variables and return a validated mapping."""
    env_path = Path(__file__).resolve().parent.parent.parent / ".env"
    load_dotenv(env_path)

    values = {
        "GOOGLE_API_KEY": os.getenv("GOOGLE_API_KEY", "").strip(),
        "N8N_WEBHOOK_SECRET": os.getenv("N8N_WEBHOOK_SECRET", "").strip(),
        "MONGODB_URI": os.getenv("MONGODB_URI", "mongodb://localhost:27017").strip(),
        "MONGODB_DB": os.getenv("MONGODB_DB", "mediflow").strip(),
        "JWT_SECRET": os.getenv("JWT_SECRET", "").strip(),
        "ACCESS_TOKEN_EXPIRE_MINUTES": os.getenv(
            "ACCESS_TOKEN_EXPIRE_MINUTES", "1440"
        ).strip(),
        "SMTP_HOST": os.getenv("SMTP_HOST", "").strip(),
        "SMTP_PORT": os.getenv("SMTP_PORT", "587").strip(),
        "SMTP_USERNAME": os.getenv("SMTP_USERNAME", "").strip(),
        "SMTP_PASSWORD": os.getenv("SMTP_PASSWORD", "").strip(),
        "SMTP_FROM_EMAIL": os.getenv("SMTP_FROM_EMAIL", "").strip(),
        "SMTP_FROM_NAME": os.getenv("SMTP_FROM_NAME", "MediFlow").strip(),
        "SMTP_USE_TLS": os.getenv("SMTP_USE_TLS", "true").strip().lower(),
        "DEFAULT_DOCTOR_NAME": os.getenv("DEFAULT_DOCTOR_NAME", "Dr. Anika Rao").strip(),
        "CLINIC_TIMEZONE": os.getenv("CLINIC_TIMEZONE", "Asia/Kathmandu").strip(),
        "CLINIC_OPEN_HOUR": os.getenv("CLINIC_OPEN_HOUR", "9").strip(),
        "CLINIC_CLOSE_HOUR": os.getenv("CLINIC_CLOSE_HOUR", "17").strip(),
        "CLINIC_SLOT_MINUTES": os.getenv("CLINIC_SLOT_MINUTES", "30").strip(),
    }

    required = [
        "GOOGLE_API_KEY",
        "MONGODB_URI",
        "MONGODB_DB",
        "JWT_SECRET",
    ]
    missing = [key for key in required if not values[key]]

    if missing:
        raise ValueError(
            "Missing required environment variables: " + ", ".join(missing)
        )

    return values


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings after validating required environment variables."""
    values = _load_env()
    return Settings(
        google_api_key=values["GOOGLE_API_KEY"],
        n8n_webhook_secret=values["N8N_WEBHOOK_SECRET"] or None,
        mongodb_uri=values["MONGODB_URI"],
        mongodb_db=values["MONGODB_DB"],
        jwt_secret=values["JWT_SECRET"],
        access_token_expire_minutes=int(values["ACCESS_TOKEN_EXPIRE_MINUTES"]),
        smtp_host=values["SMTP_HOST"] or None,
        smtp_port=int(values["SMTP_PORT"]),
        smtp_username=values["SMTP_USERNAME"] or None,
        smtp_password=values["SMTP_PASSWORD"] or None,
        smtp_from_email=values["SMTP_FROM_EMAIL"] or None,
        smtp_from_name=values["SMTP_FROM_NAME"],
        smtp_use_tls=values["SMTP_USE_TLS"] in {"1", "true", "yes", "on"},
        default_doctor_name=values["DEFAULT_DOCTOR_NAME"],
        clinic_timezone=values["CLINIC_TIMEZONE"],
        clinic_open_hour=int(values["CLINIC_OPEN_HOUR"]),
        clinic_close_hour=int(values["CLINIC_CLOSE_HOUR"]),
        clinic_slot_minutes=int(values["CLINIC_SLOT_MINUTES"]),
    )


def validate_settings() -> None:
    """Validate settings at startup to fail fast if misconfigured."""
    _ = get_settings()
