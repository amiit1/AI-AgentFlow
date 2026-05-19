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
    n8n_webhook_secret: str
    firebase_credentials_file: str
    firebase_project_id: str
    firebase_mail_collection: str
    default_doctor_name: str


def _load_env() -> dict[str, str]:
    """Load environment variables and return a validated mapping."""
    env_path = Path(__file__).resolve().parent.parent.parent / ".env"
    load_dotenv(env_path)

    values = {
        "GOOGLE_API_KEY": os.getenv("GOOGLE_API_KEY", "").strip(),
        "N8N_WEBHOOK_SECRET": os.getenv("N8N_WEBHOOK_SECRET", "").strip(),
        "FIREBASE_CREDENTIALS_FILE": os.getenv(
            "FIREBASE_CREDENTIALS_FILE", "firebase_credentials.json"
        ).strip(),
        "FIREBASE_PROJECT_ID": os.getenv("FIREBASE_PROJECT_ID", "").strip(),
        "FIREBASE_MAIL_COLLECTION": os.getenv("FIREBASE_MAIL_COLLECTION", "mail").strip(),
        "DEFAULT_DOCTOR_NAME": os.getenv("DEFAULT_DOCTOR_NAME", "Dr. Anika Rao").strip(),
    }

    required = [
        "GOOGLE_API_KEY",
        "N8N_WEBHOOK_SECRET",
        "FIREBASE_CREDENTIALS_FILE",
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
        n8n_webhook_secret=values["N8N_WEBHOOK_SECRET"],
        firebase_credentials_file=values["FIREBASE_CREDENTIALS_FILE"],
        firebase_project_id=values["FIREBASE_PROJECT_ID"],
        firebase_mail_collection=values["FIREBASE_MAIL_COLLECTION"],
        default_doctor_name=values["DEFAULT_DOCTOR_NAME"],
    )


def validate_settings() -> None:
    """Validate settings at startup to fail fast if misconfigured."""
    _ = get_settings()
