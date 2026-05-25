from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from services import calendar, notify, sheets
from state import AppointmentState

LOGGER = logging.getLogger(__name__)
NEPAL_TZ = ZoneInfo("Asia/Kathmandu")


def _missing_booking_fields(state: AppointmentState) -> list[str]:
    missing: list[str] = []
    if not (state.get("patient_name") or "").strip():
        missing.append("patient_name")
    if not (state.get("patient_email") or "").strip():
        missing.append("patient_email")
    if not state.get("symptoms"):
        missing.append("symptoms")
    return missing


def _next_question(missing: list[str]) -> str:
    if "symptoms" in missing:
        return "What is the reason for your visit or the main symptoms you want the doctor to review?"
    if "patient_name" in missing:
        return "What is your full name for the appointment record?"
    if "patient_email" in missing:
        return "What email address should we use for the appointment confirmation?"
    return "Please review the appointment details before confirming."


CONFIRMATION_PHRASES = {
    "yes",
    "yeah",
    "yep",
    "ok",
    "okay",
    "confirm",
    "confirmed",
    "book it",
    "looks good",
    "that works",
    "that time works",
    "please book",
}

REJECTION_PHRASES = {
    "no",
    "not",
    "change",
    "different",
    "another",
    "reschedule",
    "pick another",
}


def _latest_message(state: AppointmentState) -> str:
    message_log = state.get("message_log") or []
    return str(message_log[-1]).strip().lower() if message_log else ""


def _is_confirmation_message(state: AppointmentState) -> bool:
    latest = _latest_message(state)
    return any(phrase in latest for phrase in CONFIRMATION_PHRASES)


def _is_rejection_message(state: AppointmentState) -> bool:
    latest = _latest_message(state)
    return any(phrase in latest for phrase in REJECTION_PHRASES)


def _format_slot(slot_start: str | None) -> str:
    if not slot_start:
        return "the proposed time"
    try:
        parsed = datetime.fromisoformat(slot_start).astimezone(NEPAL_TZ)
    except ValueError:
        return slot_start
    return parsed.strftime("%A, %B %d at %I:%M %p NPT").replace(" 0", " ")


async def decision_engine(state: AppointmentState) -> AppointmentState:
    """Confirm or reject the appointment, then trigger downstream actions."""
    if state.get("error"):
        return state

    severity = (state.get("severity") or "medium").lower()

    if severity == "urgent":
        state["confirmed"] = False
        state[
            "response"
        ] = "Your symptoms indicate a medical emergency. Please call 102 or go to the nearest emergency room immediately."
        return state

    if state.get("available_slot") is None:
        state["confirmed"] = False
        state[
            "response"
        ] = "No appointment slots are currently available. Please call the clinic directly or try again later."
        return state

    existing_preview = state.get("appointment_preview") or {}
    had_pending_preview = bool(existing_preview)
    user_confirmed_preview = had_pending_preview and _is_confirmation_message(state)
    user_rejected_preview = had_pending_preview and _is_rejection_message(state)

    if user_rejected_preview:
        state["confirmed"] = False
        state["appointment_preview"] = None
        state["next_question"] = (
            "No problem. Tell me what you want to change: doctor, day, time, or symptoms."
        )
        state["response"] = state["next_question"]
        return state

    selected_doctor = state.get("selected_doctor") or {}
    state["appointment_preview"] = {
        "doctor_name": state.get("doctor_name"),
        "doctor_id": state.get("requested_doctor_id"),
        "doctor_specialization": selected_doctor.get("specialization")
        or existing_preview.get("doctor_specialization")
        or state.get("requested_specialization"),
        "doctor_experience_years": selected_doctor.get("experience_years")
        or existing_preview.get("doctor_experience_years"),
        "doctor_bio": selected_doctor.get("bio") or existing_preview.get("doctor_bio"),
        "doctor_rating": selected_doctor.get("rating") or existing_preview.get("doctor_rating"),
        "doctor_languages": selected_doctor.get("languages")
        or existing_preview.get("doctor_languages")
        or [],
        "slot_start": state.get("available_slot"),
        "slot_end": state.get("slot_end"),
        "severity": severity,
        "symptoms": state.get("symptoms") or [],
    }

    missing_fields = _missing_booking_fields(state)
    if missing_fields:
        state["confirmed"] = False
        state["missing_fields"] = missing_fields
        state["next_question"] = _next_question(missing_fields)
        doctor_text = state.get("doctor_name") or "a doctor"
        state["response"] = (
            f"I found an available slot with {doctor_text} at {state.get('available_slot')}. "
            f"{state['next_question']}"
        )
        return state

    if not user_confirmed_preview:
        doctor_text = state.get("doctor_name") or "a doctor"
        slot_text = _format_slot(state.get("available_slot"))
        state["confirmed"] = False
        state["next_question"] = (
            f"I can book you with {doctor_text} on {slot_text}. "
            "Please reply yes to confirm this day and time, or tell me what you want to change."
        )
        state["response"] = state["next_question"]
        return state

    # Check if guidelines suggest blocking the appointment
    guidelines = state.get("clinic_guidelines", "").lower()
    # Simple rule-based check based on RAG output for demonstration. 
    # If the RAG pulls up the "Walk-in vs Scheduled" rule for routine checkups.
    if "routine checkups" in guidelines and "least 48 hours" in guidelines:
        # We could add logic here to verify the slot is 48 hours away, 
        # but for now we just append a friendly reminder to the response.
        reminder = "\n\nPlease note: Clinic guidelines state that routine checkups should be scheduled at least 48 hours in advance."
    else:
        reminder = ""

    appointment_id = ""
    try:
        doctor_id = state.get("requested_doctor_id") or state.get("selected_doctor_id")
        if not calendar.is_slot_available(
            state.get("available_slot", ""),
            state.get("slot_end", ""),
            doctor_id=doctor_id,
        ):
            state["confirmed"] = False
            state["appointment_preview"] = None
            state["next_question"] = None
            state["response"] = (
                "That doctor's slot was just taken. Please send your symptoms again "
                "or choose another doctor so I can find the next available time."
            )
            return state

        appointment_payload = dict(state)
        appointment_payload["status"] = "confirmed"
        appointment_payload["confirmed"] = True

        # Write the appointment via the MongoDB-backed appointments service.
        appointment_id = await asyncio.to_thread(sheets.write_appointment, appointment_payload)
        state["appointment_id"] = appointment_id

        await asyncio.to_thread(calendar.create_calendar_event, state)
        await asyncio.to_thread(notify.send_confirmation_email, state)

        state["confirmed"] = True
        state["status"] = "confirmed"
        state["appointment_preview"] = None
        state["next_question"] = None
        state["response"] = (
            f"Your appointment is confirmed for "
            f"{state.get('available_slot')} with {state.get('doctor_name') or 'a doctor'}."
            f" A confirmation email has been sent to {state.get('patient_email')}."
            f"{reminder}"
        )
    except Exception as exc:
        LOGGER.exception("Decision engine failed")
        if appointment_id:
            await asyncio.to_thread(
                sheets.update_appointment_status, appointment_id, False, str(exc)
            )
        state["confirmed"] = False
        state["error"] = str(exc)
        state[
            "response"
        ] = "We were unable to complete your booking due to a system error. Please try again later."

    return state
