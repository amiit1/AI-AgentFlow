from __future__ import annotations

import asyncio
import logging

from state import AppointmentState
from services import sheets

LOGGER = logging.getLogger(__name__)


async def memory_agent(state: AppointmentState) -> AppointmentState:
    """Retrieve patient history from Firestore when available."""
    if state.get("error"):
        return state

    patient_id = str(state.get("patient_id") or "").strip()
    if not patient_id:
        state["history"] = "New patient - no prior records."
        return state

    try:
        history = await asyncio.to_thread(sheets.get_patient_history, patient_id)
        state["history"] = history
    except Exception as exc:
        LOGGER.exception("Failed to fetch patient history")
        state["history"] = ""

    return state
