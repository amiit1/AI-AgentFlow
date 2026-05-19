from __future__ import annotations

from functools import lru_cache
import os

import firebase_admin
from firebase_admin import auth, credentials, firestore

from config.settings import get_settings


@lru_cache
def _get_firebase_app() -> firebase_admin.App:
    """Initialize and cache the Firebase Admin app."""
    settings = get_settings()
    credentials_path = settings.firebase_credentials_file

    if not os.path.exists(credentials_path):
        raise FileNotFoundError(
            f"Firebase credentials file not found: {credentials_path}."
        )

    try:
        return firebase_admin.get_app()
    except ValueError:
        cred = credentials.Certificate(credentials_path)
        options = {}
        if settings.firebase_project_id:
            options["projectId"] = settings.firebase_project_id
        return firebase_admin.initialize_app(cred, options or None)


def get_firestore_client() -> firestore.Client:
    """Return a Firestore client using the cached Firebase app."""
    app = _get_firebase_app()
    return firestore.client(app)


def verify_id_token(id_token: str) -> dict:
    """Verify a Firebase ID token and return its decoded claims."""
    _ = _get_firebase_app()
    return auth.verify_id_token(id_token)
