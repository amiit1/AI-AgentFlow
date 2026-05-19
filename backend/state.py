from __future__ import annotations

from typing import List, Optional, TypedDict


class AppointmentState(TypedDict, total=False):
    """Shared state schema for the appointment workflow."""

    session_id: str
    user_id: Optional[str]
    patient_id: Optional[str]
    patient_name: Optional[str]
    patient_email: Optional[str]
    patient_phone: Optional[str]
    symptoms: List[str]
    severity: Optional[str]
    history: Optional[str]
    available_slot: Optional[str]
    slot_end: Optional[str]
    doctor_name: Optional[str]
    appointment_id: Optional[str]
    status: Optional[str]
    confirmed: bool
    response: str
    message_log: List[str]
    error: Optional[str]


def build_state(payload: dict) -> AppointmentState:
    """Normalize an incoming payload into a complete AppointmentState."""
    message_log = payload.get("message_log") or []
    if not isinstance(message_log, list):
        message_log = [str(message_log)]

    symptoms = payload.get("symptoms") or []
    if not isinstance(symptoms, list):
        symptoms = [str(symptoms)]

    state: AppointmentState = {
        "session_id": str(payload.get("session_id", "")),
        "user_id": payload.get("user_id"),
        "patient_id": payload.get("patient_id"),
        "patient_name": payload.get("patient_name"),
        "patient_email": payload.get("patient_email"),
        "patient_phone": payload.get("patient_phone"),
        "symptoms": [str(item) for item in symptoms if item is not None],
        "severity": payload.get("severity"),
        "history": payload.get("history"),
        "available_slot": payload.get("available_slot"),
        "slot_end": payload.get("slot_end"),
        "doctor_name": payload.get("doctor_name"),
        "appointment_id": payload.get("appointment_id"),
        "status": payload.get("status"),
        "confirmed": bool(payload.get("confirmed", False)),
        "response": payload.get("response", ""),
        "message_log": [str(item) for item in message_log if item is not None],
        "error": payload.get("error"),
    }

    return state
