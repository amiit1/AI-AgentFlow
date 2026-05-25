from __future__ import annotations

import asyncio
import logging

from state import AppointmentState
from services import sheets
from services.rag import search_guidelines

LOGGER = logging.getLogger(__name__)


async def memory_agent(state: AppointmentState) -> AppointmentState:
    """Retrieve patient history from MongoDB and relevant clinic guidelines via RAG."""
    if state.get("error"):
        return state

    patient_id = str(state.get("patient_id") or "").strip()
    
    # 1. Fetch Patient History
    if not patient_id:
        state["history"] = "New patient - no prior records."
    else:
        try:
            history = await asyncio.to_thread(sheets.get_patient_history, patient_id)
            state["history"] = history
        except Exception as exc:
            LOGGER.exception("Failed to fetch patient history")
            state["history"] = ""

    # 2. Fetch Relevant Clinic Guidelines using RAG
    symptoms = ", ".join(state.get("symptoms") or [])
    specialization = state.get("requested_specialization") or ""
    
    rag_query = f"{symptoms} {specialization}".strip()
    
    try:
        if rag_query:
            guidelines = await asyncio.to_thread(search_guidelines, rag_query)
            state["clinic_guidelines"] = guidelines
        else:
            state["clinic_guidelines"] = ""
    except Exception as exc:
        LOGGER.exception("Failed to fetch clinic guidelines")
        state["clinic_guidelines"] = ""

    return state
