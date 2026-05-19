from __future__ import annotations

import asyncio
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from services.firebase import get_firestore_client

IST = ZoneInfo("Asia/Kolkata")
SLOT_DURATION = timedelta(minutes=30)


def _ensure_aware(value: datetime) -> datetime:
    """Ensure a datetime is timezone-aware, defaulting to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _round_up_to_slot(value: datetime) -> datetime:
    """Round up to the next 30-minute boundary."""
    value = value.replace(second=0, microsecond=0)
    remainder = value.minute % 30
    if remainder == 0:
        return value
    return value + timedelta(minutes=30 - remainder)


def _next_business_date(value: datetime) -> datetime:
    """Advance to the next business day at 9:00 AM IST if needed."""
    next_day = value.date()
    while next_day.weekday() >= 5:
        next_day += timedelta(days=1)
    return datetime.combine(next_day, time(9, 0), tzinfo=IST)


def _slot_overlaps(slot_start: datetime, slot_end: datetime, busy: list[tuple[datetime, datetime]]) -> bool:
    """Return True if the slot overlaps any busy period."""
    for busy_start, busy_end in busy:
        if slot_start < busy_end and slot_end > busy_start:
            return True
    return False


def _fetch_busy_ranges(window_start: datetime, window_end: datetime) -> list[tuple[datetime, datetime]]:
    """Fetch busy ranges from Firestore appointments within the window."""
    db = get_firestore_client()
    appointments_ref = db.collection("appointments")

    query = (
        appointments_ref
        .where("confirmed", "==", True)
        .where("slot_start_ts", ">=", window_start.astimezone(timezone.utc))
        .where("slot_start_ts", "<", window_end.astimezone(timezone.utc))
    )

    busy_ranges: list[tuple[datetime, datetime]] = []
    try:
        for doc in query.stream():
            data = doc.to_dict() or {}
            start_ts = data.get("slot_start_ts")
            end_ts = data.get("slot_end_ts")
            if not start_ts or not end_ts:
                continue
            start_dt = _ensure_aware(start_ts).astimezone(IST)
            end_dt = _ensure_aware(end_ts).astimezone(IST)
            busy_ranges.append((start_dt, end_dt))
    except Exception as exc:
        print(f"Skipping Firestore busy ranges due to setup error: {exc}")

    return busy_ranges


def _find_next_available_slot(within_hours: int) -> tuple[str | None, str | None]:
    """Return the next available 30-minute slot from Firestore appointments."""
    window_start = datetime.now(IST)
    window_end = window_start + timedelta(hours=within_hours)
    busy_ranges = _fetch_busy_ranges(window_start, window_end)

    current = _round_up_to_slot(window_start)

    while current < window_end:
        if current.weekday() >= 5:
            current = _next_business_date(current + timedelta(days=1))
            continue

        day_start = datetime.combine(current.date(), time(9, 0), tzinfo=IST)
        day_end = datetime.combine(current.date(), time(17, 0), tzinfo=IST)

        if current < day_start:
            current = day_start

        slot_start = _round_up_to_slot(current)
        slot_end = slot_start + SLOT_DURATION

        if slot_end > day_end or slot_end > window_end:
            current = _next_business_date(current + timedelta(days=1))
            continue

        if not _slot_overlaps(slot_start, slot_end, busy_ranges):
            return slot_start.isoformat(), slot_end.isoformat()

        current = slot_end

    return None, None


async def get_next_available_slot(within_hours: int) -> tuple[str | None, str | None]:
    """
    Find the next free 30-minute window from Firestore appointments.
    Search from now() to now() + within_hours, restricted to 9AM-5PM Mon-Fri IST.
    Return (slot_start_iso, slot_end_iso) or (None, None) if none found.
    """
    return await asyncio.to_thread(_find_next_available_slot, within_hours)


def create_calendar_event(state: dict) -> str:
    """
    Record a calendar event document in Firestore for audit purposes.
    Returns the created event document ID.
    """
    db = get_firestore_client()
    event_ref = db.collection("calendar_events").document()

    event_data = {
        "appointment_id": state.get("appointment_id"),
        "patient_id": state.get("patient_id"),
        "patient_name": state.get("patient_name"),
        "patient_email": state.get("patient_email"),
        "symptoms": state.get("symptoms") or [],
        "severity": state.get("severity"),
        "slot_start": state.get("available_slot"),
        "slot_end": state.get("slot_end"),
        "doctor_name": state.get("doctor_name"),
        "created_at": datetime.now(timezone.utc),
    }

    event_ref.set(event_data)
    return event_ref.id
