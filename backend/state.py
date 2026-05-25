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
    profile_context: Optional[str]
    appointments_context: Optional[str]
    clinic_guidelines: Optional[str]
    available_slot: Optional[str]
    slot_end: Optional[str]
    doctor_name: Optional[str]
    requested_specialization: Optional[str]
    requested_doctor_id: Optional[str]
    appointment_id: Optional[str]
    status: Optional[str]
    confirmed: bool
    response: str
    message_log: List[str]
    error: Optional[str]
    intent: Optional[str]
    doctors: Optional[List[dict]]
    missing_fields: List[str]
    next_question: Optional[str]
    appointment_preview: Optional[dict]
    selected_doctor_id: Optional[str]
    selected_doctor: Optional[dict]
    graph_trace: List[str]
    graph_topology: Optional[dict]
    skip_decision: Optional[bool]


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
        "profile_context": payload.get("profile_context"),
        "appointments_context": payload.get("appointments_context"),
        "available_slot": payload.get("available_slot"),
        "slot_end": payload.get("slot_end"),
        "doctor_name": payload.get("doctor_name"),
        "requested_specialization": payload.get("requested_specialization"),
        "requested_doctor_id": payload.get("requested_doctor_id"),
        "appointment_id": payload.get("appointment_id"),
        "status": payload.get("status"),
        "confirmed": bool(payload.get("confirmed", False)),
        "response": payload.get("response", ""),
        "message_log": [str(item) for item in message_log if item is not None],
        "error": payload.get("error"),
        "intent": payload.get("intent"),
        "doctors": payload.get("doctors"),
        "missing_fields": payload.get("missing_fields") or [],
        "next_question": payload.get("next_question"),
        "appointment_preview": payload.get("appointment_preview"),
        "selected_doctor_id": payload.get("selected_doctor_id"),
        "selected_doctor": payload.get("selected_doctor"),
        "graph_trace": payload.get("graph_trace") or [],
        "graph_topology": payload.get("graph_topology"),
        "skip_decision": payload.get("skip_decision"),
    }

    return state
