from __future__ import annotations

import logging
from typing import Optional

from config.settings import get_settings
from services.calendar import get_next_available_slot
from services.mongo import get_database
from state import AppointmentState

LOGGER = logging.getLogger(__name__)


async def _resolve_doctor(state: AppointmentState) -> tuple[Optional[str], Optional[str]]:
    """Resolve a doctor name and ID based on requests."""
    requested_doc_id = state.get("requested_doctor_id")
    requested_spec = state.get("requested_specialization")
    
    try:
        db = get_database()
    except Exception:
        settings = get_settings()
        return settings.default_doctor_name, None
    
    try:
        if requested_doc_id:
            from services.mongo import oid

            try:
                doc = db.doctors.find_one({"_id": oid(requested_doc_id)})
            except ValueError:
                doc = None
            if doc:
                return doc.get("full_name"), str(doc["_id"])

        if requested_spec:
            doc = db.doctors.find_one(
                {"specialization": requested_spec, "is_available": True}
            )
            if doc:
                return doc.get("full_name"), str(doc["_id"])
    except Exception:
        pass
            
    settings = get_settings()
    return settings.default_doctor_name, None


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
        
        doctor_name, doctor_id = await _resolve_doctor(state)
        state["doctor_name"] = doctor_name
        state["requested_doctor_id"] = doctor_id
        state["selected_doctor_id"] = doctor_id

    except Exception as exc:
        LOGGER.exception("Scheduling agent failed")
        state["error"] = f"Scheduling agent failed: {exc}"
        state["available_slot"] = None
        state["slot_end"] = None
        state["response"] = "Unable to schedule an appointment right now. Please try again later."

    return state
