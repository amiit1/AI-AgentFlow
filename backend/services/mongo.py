from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

from config.settings import get_settings


@lru_cache
def get_mongo_client() -> MongoClient:
    """Return a cached MongoDB client."""
    settings = get_settings()
    return MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=3000)


def get_database() -> Database:
    """Return the configured MongoDB database."""
    settings = get_settings()
    return get_mongo_client()[settings.mongodb_db]


def ensure_indexes() -> None:
    """Create indexes required by application queries."""
    db = get_database()
    db.users.create_index([("email", ASCENDING)], unique=True)
    db.patients.create_index([("user_id", ASCENDING)], unique=True)
    db.appointments.create_index([("user_id", ASCENDING), ("slot_start", DESCENDING)])
    db.appointments.create_index([("status", ASCENDING), ("slot_start_ts", ASCENDING)])
    db.calendar_blocks.create_index([("start", ASCENDING), ("end", ASCENDING)])
    db.doctors.create_index([("is_available", ASCENDING), ("specialization", ASCENDING)])
    db.chat_sessions.create_index(
        [("user_id", ASCENDING), ("session_id", ASCENDING)], unique=True
    )


def now_utc() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc)


def oid(value: str) -> ObjectId:
    """Convert a string to ObjectId, raising ValueError if invalid."""
    if not ObjectId.is_valid(value):
        raise ValueError("Invalid id")
    return ObjectId(value)


def serialize_doc(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert Mongo-specific values into JSON-safe values."""
    if doc is None:
        return None

    result: dict[str, Any] = {}
    for key, value in doc.items():
        if key == "_id":
            result["id"] = str(value)
        elif isinstance(value, ObjectId):
            result[key] = str(value)
        elif isinstance(value, datetime):
            result[key] = value.isoformat()
        elif isinstance(value, list):
            result[key] = [
                serialize_doc(item) if isinstance(item, dict) else item for item in value
            ]
        elif isinstance(value, dict):
            nested = serialize_doc(value)
            result[key] = nested if nested is not None else {}
        else:
            result[key] = value
    return result
