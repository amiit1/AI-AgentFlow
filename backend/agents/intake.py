from __future__ import annotations

import json
import logging

from langchain.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from config.settings import get_settings
from state import AppointmentState

LOGGER = logging.getLogger(__name__)

BOOKING_HINTS = (
    "book",
    "schedule",
    "full name",
    "email address",
    "appointment record",
)

APPOINTMENT_INFO_HINTS = (
    "my appointment",
    "my appointments",
    "upcoming appointment",
    "appointment status",
    "when is my appointment",
    "what appointment",
    "confirm appointment",
)

DOCTOR_DISCOVERY_HINTS = (
    "doctor",
    "doctors",
    "specialist",
    "specialists",
    "specialty",
    "specialties",
    "available doctors",
    "get me a doctor",
)

GENERAL_HINTS = (
    "hours",
    "open",
    "location",
    "address",
    "contact",
    "when are you open",
)

SYMPTOM_HINTS = (
    "fever",
    "headache",
    "pain",
    "ache",
    "cough",
    "cold",
    "flu",
    "rash",
    "dizzy",
    "dizziness",
    "nausea",
    "vomit",
    "sore throat",
    "shortness of breath",
    "chest pain",
    "back pain",
    "abdominal pain",
    "tooth pain",
    "ear pain",
    "eye",
    "eye issue",
    "dry eyes",
    "vision",
    "vision changes",
    "sinus",
    "weakness",
)


def _conversation_text(message_log: list[str]) -> str:
    """Return a compact conversation snapshot for extraction and heuristics."""
    return "\n".join(str(item) for item in message_log[-6:] if item is not None).strip().lower()


def _extract_symptoms(conversation: str) -> list[str]:
    """Extract a small set of symptom clues without relying only on the model."""
    found: list[str] = []
    for hint in SYMPTOM_HINTS:
        if hint in conversation and hint not in found:
            found.append(hint)
    return found


def _infer_intent(conversation: str, parsed_intent: str | None) -> str:
    """Apply deterministic intent overrides to keep booking flows stable."""
    if any(hint in conversation for hint in APPOINTMENT_INFO_HINTS):
        return "general"

    if any(hint in conversation for hint in BOOKING_HINTS):
        return "booking"

    if _extract_symptoms(conversation):
        return "booking"

    if any(hint in conversation for hint in GENERAL_HINTS):
        return "general"

    if any(hint in conversation for hint in DOCTOR_DISCOVERY_HINTS):
        return "doctor_discovery"

    return parsed_intent or "booking"


async def intake_agent(state: AppointmentState) -> AppointmentState:
    """Parse a free-text patient message into structured intake fields."""
    if state.get("error"):
        return state

    message_log = state.get("message_log") or []
    conversation = _conversation_text(message_log)
    user_message = str(message_log[-1]) if message_log else ""
    profile_context = state.get("profile_context") or "No saved patient profile details."
    appointments_context = state.get("appointments_context") or "No existing appointment records."

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a medical intake assistant. Extract patient information from the message below. "
                "Respond ONLY with a valid JSON object - no markdown, no extra text - with keys: "
                '"name" (string or null), "email" (string or null), "phone" (string or null), '
                '"symptoms" (array of strings, empty array if none mentioned), '
                '"intent" ("booking" only if the user explicitly wants to schedule/book an appointment, '
                '"doctor_discovery" if the user asks about doctors, specialists, specialties, availability, or a specific doctor, '
                '"general" if the user is asking other clinic questions such as hours or location). '
                "Use the full conversation context, not just the final user message. "
                "Do not classify doctor browsing as booking unless the user clearly asks to book or schedule. "
                "If the assistant just asked for booking details and the user replies with a name, email, or symptoms, keep intent as booking.",
            ),
            (
                "human",
                "Conversation:\nAssistant: What is your full name for the appointment record?\nUser: Diwas Shrestha\nIntent: booking",
            ),
            ("human", "Conversation:\nUser: Which cardiologists do you have?\nIntent: doctor_discovery"),
            ("human", "Conversation:\nUser: Show me available doctors.\nIntent: doctor_discovery"),
            ("human", "Conversation:\nUser: What are your hours?\nIntent: general"),
            (
                "human",
                "Saved patient profile:\n{profile_context}\n\n"
                "Existing appointments:\n{appointments_context}\n\n"
                "Conversation:\n{conversation}\n\nCurrent message: {user_message}",
            ),
        ]
    )

    settings = get_settings()
    llm = ChatGoogleGenerativeAI(
        model="gemini-3.1-flash-lite",
        google_api_key=settings.google_api_key,
        temperature=0,
    )

    try:
        messages = prompt.format_prompt(
            profile_context=profile_context,
            appointments_context=appointments_context,
            conversation=conversation,
            user_message=user_message,
        ).to_messages()
        response = await llm.ainvoke(messages)
        raw_content = response.content
        if not isinstance(raw_content, str):
            raw_content = json.dumps(raw_content)
        parsed = json.loads(raw_content)

        state["patient_name"] = parsed.get("name") or state.get("patient_name")
        state["patient_email"] = parsed.get("email") or state.get("patient_email")
        state["patient_phone"] = parsed.get("phone") or state.get("patient_phone")
        extracted_symptoms = parsed.get("symptoms") or []
        if not isinstance(extracted_symptoms, list):
            extracted_symptoms = []
        symptoms = [str(item) for item in extracted_symptoms if item is not None]
        if not symptoms:
            symptoms = _extract_symptoms(conversation)
        state["symptoms"] = symptoms
        state["intent"] = _infer_intent(conversation, parsed.get("intent", "booking"))
        if state.get("appointment_preview") and any(
            term in user_message.lower()
            for term in ["yes", "confirm", "book", "no", "change", "different", "another"]
        ):
            state["intent"] = "booking"

    except json.JSONDecodeError as exc:
        LOGGER.exception("Failed to parse intake JSON")
        state["error"] = f"Intake agent failed to parse JSON: {exc}"
    except Exception as exc:
        LOGGER.exception("Intake agent failed")
        state["error"] = f"Intake agent failed: {exc}"

    return state
