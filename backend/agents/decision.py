from __future__ import annotations

import asyncio
import logging

from services import calendar, notify, sheets
from state import AppointmentState

LOGGER = logging.getLogger(__name__)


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

    if state.get("patient_name") is None or state.get("patient_email") is None:
        state["confirmed"] = False
        state[
            "response"
        ] = "We need your full name and email to complete the booking. Please provide them and try again."
        return state

    appointment_id = ""
    try:
        appointment_payload = dict(state)
        appointment_payload["status"] = "pending"  # Start as pending, require email confirmation

        # Write to Firestore via the appointments service
        appointment_id = await asyncio.to_thread(sheets.write_appointment, appointment_payload)
        state["appointment_id"] = appointment_id

        await asyncio.to_thread(calendar.create_calendar_event, state)
        await asyncio.to_thread(notify.send_confirmation_email, state)

        state["confirmed"] = False  # Not confirmed until email is verified
        state["response"] = (
            f"A confirmation link has been sent to {state.get('patient_email')}. "
            f"Please click the link to confirm your appointment for "
            f"{state.get('available_slot')} with {state.get('doctor_name') or 'a doctor'}."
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
