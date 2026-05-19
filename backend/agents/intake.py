from __future__ import annotations

import json
import logging

from langchain.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from config.settings import get_settings
from state import AppointmentState

LOGGER = logging.getLogger(__name__)


async def intake_agent(state: AppointmentState) -> AppointmentState:
    """Parse a free-text patient message into structured intake fields."""
    if state.get("error"):
        return state

    message_log = state.get("message_log") or []
    user_message = str(message_log[-1]) if message_log else ""

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a medical intake assistant. Extract patient information from the message below. "
                "Respond ONLY with a valid JSON object - no markdown, no extra text - with keys: "
                '"name" (string or null), "email" (string or null), "phone" (string or null), '
                '"symptoms" (array of strings, empty array if none mentioned).',
            ),
            ("human", "{user_message}"),
        ]
    )

    settings = get_settings()
    llm = ChatGoogleGenerativeAI(
        model="gemini-3.1-flash-lite-preview",
        google_api_key=settings.google_api_key,
        temperature=0,
    )

    try:
        messages = prompt.format_prompt(user_message=user_message).to_messages()
        response = await llm.ainvoke(messages)
        raw_content = response.content
        if not isinstance(raw_content, str):
            raw_content = json.dumps(raw_content)
        parsed = json.loads(raw_content)

        state["patient_name"] = parsed.get("name")
        state["patient_email"] = parsed.get("email")
        state["patient_phone"] = parsed.get("phone")

        symptoms = parsed.get("symptoms") or []
        if not isinstance(symptoms, list):
            symptoms = []
        state["symptoms"] = [str(item) for item in symptoms if item is not None]

    except json.JSONDecodeError as exc:
        LOGGER.exception("Failed to parse intake JSON")
        state["error"] = f"Intake agent failed to parse JSON: {exc}"
    except Exception as exc:
        LOGGER.exception("Intake agent failed")
        state["error"] = f"Intake agent failed: {exc}"

    return state
