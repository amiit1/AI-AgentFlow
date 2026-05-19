from __future__ import annotations

import logging

from config.settings import get_settings
from services.calendar import get_next_available_slot
from state import AppointmentState

LOGGER = logging.getLogger(__name__)


async def scheduling_agent(state: AppointmentState) -> AppointmentState:
    """Find the next available appointment slot based on severity."""
    if state.get("error"):
        return state

    severity = (state.get("severity") or "medium").lower()

    match severity:
        case "urgent":
            within_hours = 24
        case "low":
            within_hours = 168
        case _:
            within_hours = 48

    try:
        slot_start, slot_end = await get_next_available_slot(within_hours)
        if slot_start is None:
            slot_start, slot_end = await get_next_available_slot(within_hours + 72)

        if slot_start is None:
            state["available_slot"] = None
            state["slot_end"] = None
            state["response"] = (
                "No appointment slots are currently available. "
                "Please call the clinic directly or try again later."
            )
            return state

        state["available_slot"] = slot_start
        state["slot_end"] = slot_end
        settings = get_settings()
        state["doctor_name"] = state.get("doctor_name") or settings.default_doctor_name

    except Exception as exc:
        LOGGER.exception("Scheduling agent failed")
        state["error"] = f"Scheduling agent failed: {exc}"
        state["available_slot"] = None
        state["slot_end"] = None
        state["response"] = "Unable to schedule an appointment right now. Please try again later."

    return state
