from __future__ import annotations

import logging

from langchain.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from config.settings import get_settings
from state import AppointmentState

LOGGER = logging.getLogger(__name__)


async def triage_agent(state: AppointmentState) -> AppointmentState:
    """Classify symptom severity as low, medium, or urgent."""
    if state.get("error"):
        return state

    symptoms = ", ".join(state.get("symptoms") or [])
    if not symptoms:
        symptoms = "No symptoms provided."

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a medical triage assistant. Classify the severity of the symptoms. "
                "Return only one word: low, medium, or urgent.\n\n"
                "Classification rules:\n"
                "- urgent: chest pain, shortness of breath, severe bleeding, loss of consciousness, "
                "stroke symptoms, high fever >40C, severe allergic reaction\n"
                "- medium: fever 38-40C, persistent pain >24h, signs of infection, vomiting, "
                "moderate injury, suspected fracture\n"
                "- low: common cold, mild headache, routine checkup, minor cuts, "
                "prescription refill, mild rash",
            ),
            ("human", "Symptoms: {symptoms}"),
        ]
    )

    settings = get_settings()
    llm = ChatGoogleGenerativeAI(
        model="gemini-3.1-flash-lite-preview",
        google_api_key=settings.google_api_key,
        temperature=0,
    )

    try:
        messages = prompt.format_prompt(symptoms=symptoms).to_messages()
        response = await llm.ainvoke(messages)
        severity = str(response.content).strip().lower()
        if severity not in {"low", "medium", "urgent"}:
            severity = "medium"
        state["severity"] = severity
    except Exception as exc:
        LOGGER.exception("Triage agent failed")
        state["severity"] = "medium"
        state["error"] = f"Triage agent failed: {exc}"

    return state
