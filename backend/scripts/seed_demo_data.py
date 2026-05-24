from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from pymongo import MongoClient


def main() -> None:
    """Seed non-production demo records for local/staging walkthroughs."""
    client = MongoClient(os.getenv("MONGODB_URI", "mongodb://localhost:27017"))
    db = client[os.getenv("MONGODB_DB", "mediflow")]

    now = datetime.now(timezone.utc)
    demo_patients = [
        {
            "user_id": "demo-patient-asha",
            "email": "asha.demo@example.com",
            "name": "Asha Tamang",
            "phone": "+977-9800000001",
            "allergies": "Penicillin",
            "chronic_conditions": "Mild asthma",
            "medications": "Salbutamol inhaler as needed",
            "history": [
                {
                    "date": "2026-04-12",
                    "doctor": "Dr. Anika Rao",
                    "diagnosis": "Seasonal allergy",
                    "notes": "Advised antihistamine and follow-up if symptoms worsen.",
                }
            ],
            "created_at": now,
            "updated_at": now,
        },
        {
            "user_id": "demo-patient-bibek",
            "email": "bibek.demo@example.com",
            "name": "Bibek Shrestha",
            "phone": "+977-9800000002",
            "allergies": "",
            "chronic_conditions": "Hypertension",
            "medications": "Amlodipine 5mg",
            "history": [
                {
                    "date": "2026-03-20",
                    "doctor": "Dr. Arjun Karki",
                    "diagnosis": "Blood pressure review",
                    "notes": "Continue medication and monitor BP twice weekly.",
                }
            ],
            "created_at": now,
            "updated_at": now,
        },
    ]

    for patient in demo_patients:
        db.patients.update_one(
            {"user_id": patient["user_id"]},
            {"$set": patient},
            upsert=True,
        )

    demo_appointments = [
        {
            "session_id": "demo-session-1",
            "patient_id": "demo-patient-asha",
            "user_id": "demo-patient-asha",
            "patient_name": "Asha Tamang",
            "patient_email": "asha.demo@example.com",
            "patient_phone": "+977-9800000001",
            "symptoms": ["skin rash", "itching"],
            "severity": "low",
            "slot_start": (now + timedelta(days=2)).isoformat(),
            "slot_end": (now + timedelta(days=2, minutes=30)).isoformat(),
            "slot_start_ts": now + timedelta(days=2),
            "slot_end_ts": now + timedelta(days=2, minutes=30),
            "doctor_name": "Dr. Sara Shrestha",
            "confirmed": False,
            "status": "pending",
            "created_at": now,
            "updated_at": now,
        },
        {
            "session_id": "demo-session-2",
            "patient_id": "demo-patient-bibek",
            "user_id": "demo-patient-bibek",
            "patient_name": "Bibek Shrestha",
            "patient_email": "bibek.demo@example.com",
            "patient_phone": "+977-9800000002",
            "symptoms": ["blood pressure follow-up"],
            "severity": "medium",
            "slot_start": (now + timedelta(days=5)).isoformat(),
            "slot_end": (now + timedelta(days=5, minutes=30)).isoformat(),
            "slot_start_ts": now + timedelta(days=5),
            "slot_end_ts": now + timedelta(days=5, minutes=30),
            "doctor_name": "Dr. Arjun Karki",
            "confirmed": True,
            "status": "confirmed",
            "created_at": now,
            "updated_at": now,
            "confirmed_at": now,
        },
    ]

    for appointment in demo_appointments:
        db.appointments.update_one(
            {"session_id": appointment["session_id"]},
            {"$set": appointment},
            upsert=True,
        )

    print("Seeded demo patients and appointments")


if __name__ == "__main__":
    main()
