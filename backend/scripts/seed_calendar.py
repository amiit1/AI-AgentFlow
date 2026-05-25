from __future__ import annotations

import os

from pymongo import MongoClient


def main() -> None:
    """Seed default internal clinic calendar settings."""
    client = MongoClient(os.getenv("MONGODB_URI", "mongodb://localhost:27017"))
    db = client[os.getenv("MONGODB_DB", "mediflow")]

    availability = {
        "scope": "clinic",
        "timezone": os.getenv("CLINIC_TIMEZONE", "Asia/Kathmandu"),
        "weekdays": [0, 1, 2, 3, 4],
        "open_hour": int(os.getenv("CLINIC_OPEN_HOUR", "9")),
        "close_hour": int(os.getenv("CLINIC_CLOSE_HOUR", "17")),
        "slot_minutes": int(os.getenv("CLINIC_SLOT_MINUTES", "30")),
    }
    db.clinic_availability.update_one(
        {"scope": "clinic"}, {"$set": availability}, upsert=True
    )
    print("Seeded clinic availability")


if __name__ == "__main__":
    main()
