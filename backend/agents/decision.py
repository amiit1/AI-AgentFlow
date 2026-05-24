from __future__ import annotations

import asyncio
import logging

from services import calendar, notify, sheets
from state import AppointmentState

LOGGER = logging.getLogger(__name__)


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

    state["appointment_preview"] = {
        "doctor_name": state.get("doctor_name"),
        "doctor_id": state.get("requested_doctor_id"),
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
        appointment_payload = dict(state)
        appointment_payload["status"] = "pending"  # Start as pending, require email confirmation

        # Write the appointment via the MongoDB-backed appointments service.
        appointment_id = await asyncio.to_thread(sheets.write_appointment, appointment_payload)
        state["appointment_id"] = appointment_id

        await asyncio.to_thread(notify.send_confirmation_email, state)

        state["confirmed"] = False  # Not confirmed until email is verified
        state["response"] = (
            f"A confirmation link has been sent to {state.get('patient_email')}. "
            f"Please click the link to confirm your appointment for "
            f"{state.get('available_slot')} with {state.get('doctor_name') or 'a doctor'}."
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
