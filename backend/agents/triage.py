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
                "You are an expert medical triage assistant. Your goal is to classify symptom severity with high precision. "
                "Classify the severity as: low, medium, or urgent.\n\n"
                "Detailed Classification Criteria:\n"
                "- URGENT: Life-threatening or time-sensitive conditions. Includes: chest pain (potential cardiac), "
                "shortness of breath (respiratory distress), severe bleeding, loss of consciousness, "
                "signs of stroke (facial drooping, arm weakness, speech difficulty), high fever (>40C/104F), "
                "anaphylaxis, sudden severe pain (e.g., potential appendicitis or kidney stones).\n"
                "- MEDIUM: Concerning symptoms requiring evaluation within 24-48 hours. Includes: persistent fever (38-40C), "
                "persistent pain (e.g., abdominal, back) for >24h, signs of infection (redness, swelling, pus), "
                "uncontrolled vomiting or diarrhea, moderate injuries (potential sprains or stable fractures).\n"
                "- LOW: Routine or non-acute issues. Includes: common cold/flu symptoms, mild headache, "
                "routine checkups, minor cuts/scrapes, prescription refills, chronic stable conditions, "
                "mild skin rashes without fever.\n\n"
                "Consider both the type of symptom and its duration/intensity. If in doubt between two levels, "
                "prioritize patient safety and choose the higher severity. "
                "Respond with ONLY one word: low, medium, or urgent.",
            ),
            ("human", "Symptoms: {symptoms}"),
        ]
    )

    settings = get_settings()
    llm = ChatGoogleGenerativeAI(
        model="gemini-3.1-flash-lite",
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
