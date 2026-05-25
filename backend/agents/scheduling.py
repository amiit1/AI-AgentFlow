from __future__ import annotations

import logging
import re
from typing import Optional

from config.settings import get_settings
from services.calendar import get_next_available_slot, get_next_available_slot_at_time
from services.mongo import get_database, serialize_doc
from state import AppointmentState
from agents.phrases import contains_phrase

LOGGER = logging.getLogger(__name__)


SPECIALTY_KEYWORDS = {
    "cardio": "Cardiology",
    "heart": "Cardiology",
    "chest pain": "Cardiology",
    "skin": "Dermatology",
    "rash": "Dermatology",
    "derma": "Dermatology",
    "child": "Pediatrics",
    "children": "Pediatrics",
    "pediatric": "Pediatrics",
    "bone": "Orthopedics",
    "joint": "Orthopedics",
    "back pain": "Orthopedics",
    "ent": "ENT",
    "ear": "ENT",
    "throat": "ENT",
    "sore throat": "ENT",
    "pregnancy": "Gynecology",
    "women": "Gynecology",
    "brain": "Neurology",
    "neuro": "Neurology",
    "migraine": "Neurology",
    "seizure": "Neurology",
    "numbness": "Neurology",
    "stroke": "Neurology",
    "dizzy": "Neurology",
    "dizziness": "Neurology",
    "stomach": "Gastroenterology",
    "abdominal": "Gastroenterology",
    "digest": "Gastroenterology",
    "anxiety": "Psychiatry",
    "mental": "Psychiatry",
    "tooth": "Dentistry",
    "dental": "Dentistry",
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

CONFIRMATION_PHRASES = {
    "yes",
    "yeah",
    "yep",
    "ok",
    "okay",
    "confirm",
    "confirmed",
    "book it",
    "looks good",
    "that works",
    "that time works",
    "please book",
}

CHANGE_PHRASES = {
    "change",
    "different",
    "another time",
    "another doctor",
    "reschedule",
    "pick another",
}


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


def _conversation_text(state: AppointmentState) -> str:
    parts = list(state.get("symptoms") or [])
    parts.extend(state.get("message_log") or [])
    return " ".join(str(item).lower() for item in parts if item is not None)


def _latest_message(state: AppointmentState) -> str:
    message_log = state.get("message_log") or []
    return str(message_log[-1]).strip().lower() if message_log else ""


def _is_confirmation_message(state: AppointmentState) -> bool:
    return contains_phrase(_latest_message(state), CONFIRMATION_PHRASES)


def _is_change_request(state: AppointmentState) -> bool:
    return contains_phrase(_latest_message(state), CHANGE_PHRASES)


def _preferred_time(state: AppointmentState) -> tuple[int, int] | None:
    """Extract a requested clock time from the latest user message."""
    latest = _latest_message(state)
    match = re.search(r"\b([01]?\d|2[0-3])(?::([0-5]\d))?\s*(am|pm)\b", latest)
    if not match:
        return None

    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    meridiem = match.group(3)
    if meridiem == "pm" and hour != 12:
        hour += 12
    if meridiem == "am" and hour == 12:
        hour = 0
    return hour, minute


def _format_preferred_time(preferred: tuple[int, int]) -> str:
    hour, minute = preferred
    suffix = "AM" if hour < 12 else "PM"
    display_hour = hour % 12 or 12
    return f"{display_hour}:{minute:02d} {suffix}"


def _restore_preview(state: AppointmentState) -> None:
    preview = state.get("appointment_preview") or {}
    state["doctor_name"] = preview.get("doctor_name") or state.get("doctor_name")
    state["requested_doctor_id"] = preview.get("doctor_id") or state.get("requested_doctor_id")
    state["selected_doctor_id"] = preview.get("doctor_id") or state.get("selected_doctor_id")
    state["available_slot"] = preview.get("slot_start") or state.get("available_slot")
    state["slot_end"] = preview.get("slot_end") or state.get("slot_end")
    state["severity"] = preview.get("severity") or state.get("severity")
    state["symptoms"] = state.get("symptoms") or preview.get("symptoms") or []


def _infer_specialization(state: AppointmentState) -> str | None:
    requested_spec = state.get("requested_specialization")
    if requested_spec:
        return requested_spec

    conversation = _conversation_text(state)
    if contains_phrase(conversation, PRIMARY_CARE_KEYWORDS):
        if not contains_phrase(conversation, HEADACHE_NEUROLOGY_QUALIFIERS):
            return "General Practitioner"

    for keyword, specialization in SPECIALTY_KEYWORDS.items():
        if contains_phrase(conversation, {keyword}):
            return specialization
    return None


def _available_doctors(db, specialization: str | None = None) -> list[dict]:
    query: dict = {"is_available": True}
    if specialization:
        query["specialization"] = specialization
    docs = db.doctors.find(query).sort([("rating", -1), ("full_name", 1)])
    return [_doctor_payload(doc) for doc in docs]


def _find_doctor_by_id(db, doctor_id: str | None) -> dict | None:
    if not doctor_id:
        return None

    from services.mongo import oid

    try:
        doc = db.doctors.find_one({"_id": oid(doctor_id)})
    except ValueError:
        return None
    return _doctor_payload(doc) if doc else None


def _normalize_doctor_name(value: str) -> str:
    """Normalize doctor names and user text for loose name matching."""
    normalized = re.sub(r"[^a-z0-9]+", " ", value.lower())
    normalized = re.sub(r"\b(dr|doctor)\b", " ", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def _find_doctor_by_name(db, state: AppointmentState) -> dict | None:
    """Find a requested doctor mentioned by name in the latest user message."""
    latest = _normalize_doctor_name(_latest_message(state))
    if not latest:
        return None

    try:
        doctors = [_doctor_payload(doc) for doc in db.doctors.find({"is_available": True})]
    except Exception:
        return None

    exact_matches: list[dict] = []
    token_matches: list[dict] = []
    for doctor in doctors:
        name = _normalize_doctor_name(str(doctor.get("full_name") or ""))
        if not name:
            continue
        tokens = [token for token in name.split() if len(token) >= 3]
        if name in latest:
            exact_matches.append(doctor)
        elif tokens and any(contains_phrase(latest, {token}) for token in tokens):
            token_matches.append(doctor)

    if exact_matches:
        return exact_matches[0]
    if len(token_matches) == 1:
        return token_matches[0]
    return None


async def _resolve_doctor(state: AppointmentState) -> tuple[Optional[str], Optional[str]]:
    """Resolve a doctor name and ID based on requests."""
    requested_doc_id = state.get("requested_doctor_id")
    requested_spec = _infer_specialization(state)
    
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

        requested_doctor = _find_doctor_by_name(db, state)
        if requested_doctor:
            return requested_doctor.get("full_name"), requested_doctor.get("id")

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


async def _resolve_doctor_choice(state: AppointmentState) -> bool:
    """Select a doctor or ask the user to choose from matching doctors."""
    requested_doc_id = state.get("requested_doctor_id")
    requested_spec = _infer_specialization(state)

    try:
        db = get_database()
    except Exception:
        doctor_name, doctor_id = await _resolve_doctor(state)
        state["doctor_name"] = doctor_name
        state["requested_doctor_id"] = doctor_id
        state["selected_doctor_id"] = doctor_id
        return True

    if requested_doc_id:
        doctor = _find_doctor_by_id(db, requested_doc_id)
        if doctor:
            state["doctor_name"] = doctor.get("full_name")
            state["requested_doctor_id"] = doctor.get("id")
            state["selected_doctor_id"] = doctor.get("id")
            state["requested_specialization"] = doctor.get("specialization")
            state["selected_doctor"] = doctor
            return True

    requested_doctor = _find_doctor_by_name(db, state)
    if requested_doctor:
        state["doctor_name"] = requested_doctor.get("full_name")
        state["requested_doctor_id"] = requested_doctor.get("id")
        state["selected_doctor_id"] = requested_doctor.get("id")
        state["requested_specialization"] = requested_doctor.get("specialization")
        state["selected_doctor"] = requested_doctor
        return True

    doctors = _available_doctors(db, requested_spec)
    if len(doctors) > 1 and requested_spec:
        state["doctors"] = doctors
        state["confirmed"] = False
        state["available_slot"] = None
        state["slot_end"] = None
        state["next_question"] = (
            f"I found multiple available {requested_spec} doctors. "
            "Please choose one to continue booking."
        )
        state["response"] = state["next_question"]
        return False

    if len(doctors) == 1:
        doctor = doctors[0]
        state["doctor_name"] = doctor.get("full_name")
        state["requested_doctor_id"] = doctor.get("id")
        state["selected_doctor_id"] = doctor.get("id")
        state["requested_specialization"] = doctor.get("specialization")
        state["selected_doctor"] = doctor
        return True

    doctor_name, doctor_id = await _resolve_doctor(state)
    state["doctor_name"] = doctor_name
    state["requested_doctor_id"] = doctor_id
    state["selected_doctor_id"] = doctor_id
    return True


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
        if not state.get("appointment_preview") and _is_confirmation_message(state):
            state["confirmed"] = False
            state["available_slot"] = None
            state["slot_end"] = None
            state["skip_decision"] = True
            state["response"] = (
                "There is no appointment waiting for chat confirmation now. "
                "If you already received the confirmation email, use the Appointments dashboard to finalize it."
            )
            return state

        if state.get("appointment_preview") and (
            _is_confirmation_message(state) or not _is_change_request(state)
        ):
            _restore_preview(state)
            return state

        if not await _resolve_doctor_choice(state):
            return state

        doctor_id = state.get("requested_doctor_id") or state.get("selected_doctor_id")
        preferred_time = _preferred_time(state)
        if preferred_time:
            slot_start, slot_end = await get_next_available_slot_at_time(
                within_hours,
                preferred_time[0],
                preferred_time[1],
                doctor_id,
            )
            if slot_start is None:
                slot_start, slot_end = await get_next_available_slot_at_time(
                    within_hours + 72,
                    preferred_time[0],
                    preferred_time[1],
                    doctor_id,
                )
            if slot_start is None:
                state["available_slot"] = None
                state["slot_end"] = None
                state["skip_decision"] = True
                state["response"] = (
                    f"I could not find an available {_format_preferred_time(preferred_time)} "
                    "slot for that doctor. Please suggest another time or choose a different doctor."
                )
                return state
        else:
            slot_start, slot_end = await get_next_available_slot(within_hours, doctor_id)
            if slot_start is None:
                slot_start, slot_end = await get_next_available_slot(
                    within_hours + 72, doctor_id
                )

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

    except Exception as exc:
        LOGGER.exception("Scheduling agent failed")
        state["error"] = f"Scheduling agent failed: {exc}"
        state["available_slot"] = None
        state["slot_end"] = None
        state["response"] = "Unable to schedule an appointment right now. Please try again later."

    return state
