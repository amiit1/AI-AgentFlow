from __future__ import annotations

"""
Firestore collections used by this service:
- patients/{patient_id}
  fields: user_id, name, email, phone, history (list of maps)
- appointments/{appointment_id}
  fields: session_id, patient_id, user_id, patient_name, patient_email, patient_phone,
          symptoms, severity, slot_start, slot_end, slot_start_ts, slot_end_ts,
          doctor_name, confirmed, created_at, status, error
"""

from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from services.firebase import get_firestore_client

IST = ZoneInfo("Asia/Kolkata")


def _ensure_aware(value: datetime) -> datetime:
    """Ensure a datetime is timezone-aware, defaulting to IST."""
    if value.tzinfo is None:
        return value.replace(tzinfo=IST)
    return value


def _parse_iso_to_utc(value: str | None) -> datetime | None:
    """Parse an ISO timestamp into UTC for Firestore storage."""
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
        db = get_firestore_client()
        doc = db.collection("patients").document(patient_id).get()

        if not doc.exists:
            return "No prior records found."

        data = doc.to_dict() or {}
        history = data.get("history") or []
        if not history:
            return "No prior records found."

        return _format_history_entry(history[-1])
    except Exception as exc:
        print(f"Skipping patient history due to Firestore error: {exc}")
        return "No prior records found."


def write_appointment(state: dict) -> str:
    """
    Write an appointment document and upsert the patient record.
    Returns the Firestore document ID.
    """
    db = get_firestore_client()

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
        "doctor_name": state.get("doctor_name"),
        "confirmed": bool(state.get("confirmed", False)),
        "created_at": datetime.now(timezone.utc),
        "status": state.get("status") or "confirmed",
        "error": state.get("error"),
    }

    try:
        appointment_ref = db.collection("appointments").document()
        appointment_ref.set(appointment_data)

        patient_id = state.get("patient_id")
        if patient_id:
            patient_data = {
                "user_id": state.get("user_id"),
                "name": patient_name,
                "email": patient_email,
                "phone": state.get("patient_phone"),
                "updated_at": datetime.now(timezone.utc),
            }
            db.collection("patients").document(str(patient_id)).set(
                patient_data, merge=True
            )

        return appointment_ref.id
    except Exception as exc:
        print(f"Skipping writing appointment due to Firestore error: {exc}")
        return "dummy_appointment_id"


def update_appointment_status(appointment_id: str, confirmed: bool, error: str | None = None) -> None:
    """Update an appointment status after downstream processing."""
    if not appointment_id:
        return

    db = get_firestore_client()
    updates = {
        "confirmed": bool(confirmed),
        "status": "confirmed" if confirmed else "error",
        "error": error,
        "updated_at": datetime.now(timezone.utc),
    }
    db.collection("appointments").document(appointment_id).update(updates)


def get_all_appointments() -> list[dict]:
    """Return all appointment documents as a list of dicts."""
    db = get_firestore_client()
    docs = db.collection("appointments").stream()
    return [doc.to_dict() for doc in docs]
