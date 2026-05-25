from __future__ import annotations

from agents.phrases import contains_phrase
from services.mongo import get_database, serialize_doc
from state import AppointmentState


SPECIALTY_KEYWORDS = {
    "cardio": "Cardiology",
    "heart": "Cardiology",
    "skin": "Dermatology",
    "derma": "Dermatology",
    "child": "Pediatrics",
    "pediatric": "Pediatrics",
    "bone": "Orthopedics",
    "joint": "Orthopedics",
    "ent": "ENT",
    "ear": "ENT",
    "throat": "ENT",
    "women": "Gynecology",
    "pregnancy": "Gynecology",
    "brain": "Neurology",
    "neuro": "Neurology",
    "migraine": "Neurology",
    "seizure": "Neurology",
    "numbness": "Neurology",
    "stroke": "Neurology",
    "stomach": "Gastroenterology",
    "digest": "Gastroenterology",
    "mental": "Psychiatry",
    "anxiety": "Psychiatry",
    "dental": "Dentistry",
    "tooth": "Dentistry",
    "eye": "Ophthalmology",
}

PRIMARY_CARE_KEYWORDS = {
    "fever",
    "headache",
    "cold",
    "flu",
    "cough",
    "body ache",
    "fatigue",
    "weakness",
    "general checkup",
    "checkup",
    "routine",
    "prescription refill",
}

HEADACHE_NEUROLOGY_QUALIFIERS = {
    "severe headache",
    "sudden headache",
    "worst headache",
    "migraine",
    "seizure",
    "numbness",
    "stroke",
    "vision loss",
    "confusion",
    "weakness on one side",
}

CONFIRMATION_TERMS = ("confirm", "yes", "book it", "that works", "looks good")


def _doctor_payload(doc: dict) -> dict:
    data = serialize_doc(doc) or {}
    return {
        "id": data.get("id", ""),
        "full_name": data.get("full_name", ""),
        "specialization": data.get("specialization", ""),
        "experience_years": data.get("experience_years", 0),
        "is_available": data.get("is_available", False),
        "bio": data.get("bio"),
        "languages": data.get("languages") or [],
        "clinic_days": data.get("clinic_days") or [],
        "start_hour": data.get("start_hour"),
        "end_hour": data.get("end_hour"),
        "slot_minutes": data.get("slot_minutes"),
        "rating": data.get("rating"),
        "consultation_fee": data.get("consultation_fee"),
        "education": data.get("education"),
        "avatar_seed": data.get("avatar_seed"),
    }


def _requested_specialization(user_message: str) -> str | None:
    if contains_phrase(user_message, PRIMARY_CARE_KEYWORDS):
        if not contains_phrase(user_message, HEADACHE_NEUROLOGY_QUALIFIERS):
            return "General Practitioner"

    for keyword, specialization in SPECIALTY_KEYWORDS.items():
        if contains_phrase(user_message, {keyword}):
            return specialization
    return None


def _available_doctors(user_message: str) -> list[dict]:
    db = get_database()
    query: dict = {"is_available": True}
    specialization = _requested_specialization(user_message)
    if specialization:
        query["specialization"] = specialization
    docs = db.doctors.find(query).sort([("specialization", 1), ("full_name", 1)])
    return [_doctor_payload(doc) for doc in docs]


async def general_agent(state: AppointmentState) -> AppointmentState:
    """Handle doctor discovery and general, non-booking clinic queries."""
    if state.get("error"):
        return state

    message_log = state.get("message_log") or []
    user_message = str(message_log[-1]).lower() if message_log else ""
    intent = state.get("intent")
    appointments_context = state.get("appointments_context") or "No existing appointment records."
    profile_context = state.get("profile_context") or "No saved patient profile details."

    if contains_phrase(user_message, CONFIRMATION_TERMS):
        state["response"] = (
            "There is no appointment waiting for chat confirmation now. "
            "If you already received the confirmation email, use the Appointments dashboard to finalize it."
        )
        state["confirmed"] = False
        state["appointment_preview"] = None
        state["next_question"] = None
        return state

    if intent == "doctor_discovery" or any(
        term in user_message for term in ["doctor", "specialist", "specialty", "cardio", "derma"]
    ):
        try:
            doctors = _available_doctors(user_message)
            state["doctors"] = doctors
        except Exception:
            doctors = []
            state["doctors"] = []

        if doctors:
            state["response"] = (
                "Here are the available doctors. You can review their specialties first, "
                "then choose one when you are ready to book."
            )
        else:
            state["response"] = (
                "I could not find an available doctor for that specialty right now. "
                "You can try another specialty or contact the clinic."
            )
        state["confirmed"] = False
        return state

    if any(term in user_message for term in ["my appointment", "appointment status", "upcoming appointment"]):
        state["response"] = (
            f"Here is what I found in your appointment records:\n\n{appointments_context}\n\n"
            "Pending appointments can be confirmed from the Appointments dashboard."
        )
    elif any(term in user_message for term in ["my profile", "my info", "my information", "medical history"]):
        state["response"] = f"Here is the saved patient information I can use:\n\n{profile_context}"
    elif "hour" in user_message or "time" in user_message:
        state["response"] = "We are open Monday to Friday, 9:00 AM to 5:00 PM."
    elif "hello" in user_message or "hi" in user_message:
        state["response"] = "Hello. I can help you find doctors or book an appointment."
    else:
        state["response"] = (
            "I can help with doctor availability, appointment booking, and basic clinic questions."
        )

    state["confirmed"] = False
    return state
