from __future__ import annotations

"""
MongoDB collections used by this service:
- patients
  fields: user_id, name, email, phone, history (list of maps)
- appointments
  fields: session_id, patient_id, user_id, patient_name, patient_email, patient_phone,
          symptoms, severity, slot_start, slot_end, slot_start_ts, slot_end_ts,
          doctor_name, confirmed, created_at, status, error
"""

from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from services.mongo import get_database, now_utc, oid, serialize_doc

NEPAL_TZ = ZoneInfo("Asia/Kathmandu")


def _ensure_aware(value: datetime) -> datetime:
    """Ensure a datetime is timezone-aware, defaulting to Nepal time."""
    if value.tzinfo is None:
        return value.replace(tzinfo=NEPAL_TZ)
    return value


def _parse_iso_to_utc(value: str | None) -> datetime | None:
    """Parse an ISO timestamp into UTC for MongoDB storage."""
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    parsed = _ensure_aware(parsed)
    return parsed.astimezone(timezone.utc)


def _format_history_entry(entry: dict[str, Any]) -> str:
    """Format a history entry into a single string line."""
    date_value = entry.get("date") or "N/A"
    doctor_value = entry.get("doctor") or "N/A"
    diagnosis_value = entry.get("diagnosis") or "N/A"
    notes_value = entry.get("notes") or "N/A"
    return (
        f"Date: {date_value}; Doctor: {doctor_value}; "
        f"Diagnosis: {diagnosis_value}; Notes: {notes_value}"
    )


def get_patient_history(patient_id: str) -> str:
    """
    Search the patients collection for the given patient_id and return
    a formatted history string. Return "No prior records found." if empty.
    """
    try:
        db = get_database()
        filters: list[dict[str, Any]] = [{"user_id": patient_id}]
        if len(patient_id) == 24:
            try:
                filters.append({"_id": oid(patient_id)})
            except ValueError:
                pass
        doc = db.patients.find_one({"$or": filters})

        if not doc:
            return "No prior records found."

        data = doc or {}
        history = data.get("history") or []
        if not history:
            return "No prior records found."

        return _format_history_entry(history[-1])
    except Exception as exc:
        print(f"Skipping patient history due to MongoDB error: {exc}")
        return "No prior records found."


def write_appointment(state: dict) -> str:
    """
    Write an appointment document and upsert the patient record.
    Returns the MongoDB document ID.
    """
    db = get_database()

    session_id = str(state.get("session_id", "")).strip()
    patient_name = (state.get("patient_name") or "").strip()
    patient_email = (state.get("patient_email") or "").strip()
    severity = (state.get("severity") or "").strip()

    if not session_id:
        raise ValueError("session_id is required to store an appointment")
    if not patient_name or not patient_email:
        raise ValueError("patient_name and patient_email are required")
    if not severity:
        raise ValueError("severity is required")

    slot_start = state.get("available_slot")
    slot_end = state.get("slot_end")
    slot_start_ts = _parse_iso_to_utc(slot_start)
    slot_end_ts = _parse_iso_to_utc(slot_end)

    appointment_data = {
        "session_id": session_id,
        "patient_id": state.get("patient_id"),
        "user_id": state.get("user_id"),
        "patient_name": patient_name,
        "patient_email": patient_email,
        "patient_phone": state.get("patient_phone"),
        "symptoms": state.get("symptoms") or [],
        "severity": severity,
        "slot_start": slot_start,
        "slot_end": slot_end,
        "slot_start_ts": slot_start_ts,
        "slot_end_ts": slot_end_ts,
        "doctor_id": state.get("requested_doctor_id") or state.get("selected_doctor_id"),
        "doctor_name": state.get("doctor_name"),
        "confirmed": bool(state.get("confirmed", False)),
        "created_at": datetime.now(timezone.utc),
        "status": state.get("status") or "confirmed",
        "error": state.get("error"),
    }

    try:
        result = db.appointments.insert_one(appointment_data)

        patient_id = state.get("patient_id")
        user_id = state.get("user_id")
        if patient_id or user_id:
            patient_data = {
                "user_id": user_id,
                "name": patient_name,
                "email": patient_email,
                "phone": state.get("patient_phone"),
                "updated_at": now_utc(),
            }
            db.patients.update_one(
                {"user_id": str(user_id or patient_id)},
                {
                    "$set": patient_data,
                    "$setOnInsert": {"created_at": now_utc(), "history": []},
                },
                upsert=True,
            )

        return str(result.inserted_id)
    except Exception as exc:
        raise RuntimeError(f"Failed to write appointment: {exc}") from exc


def update_appointment_status(appointment_id: str, confirmed: bool, error: str | None = None) -> None:
    """Update an appointment status after downstream processing."""
    if not appointment_id:
        return

    db = get_database()
    updates = {
        "confirmed": bool(confirmed),
        "status": "confirmed" if confirmed else "error",
        "error": error,
        "updated_at": now_utc(),
    }
    db.appointments.update_one({"_id": oid(appointment_id)}, {"$set": updates})


def get_all_appointments() -> list[dict]:
    """Return all appointment documents as a list of dicts."""
    db = get_database()
    return [serialize_doc(doc) or {} for doc in db.appointments.find()]
