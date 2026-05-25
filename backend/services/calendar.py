from __future__ import annotations

import asyncio
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from config.settings import get_settings
from services.mongo import get_database, now_utc


BLOCKING_APPOINTMENT_STATUSES = ["pending", "confirmed"]


def _timezone() -> ZoneInfo:
    settings = get_settings()
    return ZoneInfo(settings.clinic_timezone)


def _slot_duration() -> timedelta:
    settings = get_settings()
    return timedelta(minutes=settings.clinic_slot_minutes)


def _ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=_timezone())
    return value.astimezone(_timezone())


def _parse_slot(value: str | datetime | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return _ensure_aware(value)
    return _ensure_aware(datetime.fromisoformat(value))


def _round_up_to_slot(value: datetime) -> datetime:
    settings = get_settings()
    value = value.replace(second=0, microsecond=0)
    remainder = value.minute % settings.clinic_slot_minutes
    if remainder == 0:
        return value
    return value + timedelta(minutes=settings.clinic_slot_minutes - remainder)


def _next_business_start(value: datetime) -> datetime:
    settings = get_settings()
    next_day = value.date()
    while next_day.weekday() >= 5:
        next_day += timedelta(days=1)
    return datetime.combine(
        next_day, time(settings.clinic_open_hour, 0), tzinfo=_timezone()
    )


def _business_window(value: datetime) -> tuple[datetime, datetime]:
    settings = get_settings()
    return (
        datetime.combine(
            value.date(), time(settings.clinic_open_hour, 0), tzinfo=_timezone()
        ),
        datetime.combine(
            value.date(), time(settings.clinic_close_hour, 0), tzinfo=_timezone()
        ),
    )


def _ranges_overlap(
    start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime
) -> bool:
    return start_a < end_b and end_a > start_b


def _get_busy_ranges(
    window_start: datetime,
    window_end: datetime,
    exclude_appointment_id: str | None = None,
    doctor_id: str | None = None,
) -> list[tuple[datetime, datetime]]:
    """Return appointment and manual-block busy ranges from MongoDB."""
    db = get_database()
    busy_ranges: list[tuple[datetime, datetime]] = []

    query: dict = {
        "status": {"$in": BLOCKING_APPOINTMENT_STATUSES},
        "slot_start_ts": {"$lt": window_end.astimezone(timezone.utc)},
        "slot_end_ts": {"$gt": window_start.astimezone(timezone.utc)},
    }
    if doctor_id:
        query["$or"] = [
            {"doctor_id": doctor_id},
            {"doctor_id": None},
            {"doctor_id": {"$exists": False}},
        ]
    if exclude_appointment_id:
        from services.mongo import oid

        try:
            query["_id"] = {"$ne": oid(exclude_appointment_id)}
        except ValueError:
            pass

    for appointment in db.appointments.find(query):
        start = _parse_slot(appointment.get("slot_start_ts") or appointment.get("slot_start"))
        end = _parse_slot(appointment.get("slot_end_ts") or appointment.get("slot_end"))
        if start and end:
            busy_ranges.append((start, end))

    block_query = {
        "start": {"$lt": window_end.astimezone(timezone.utc)},
        "end": {"$gt": window_start.astimezone(timezone.utc)},
    }
    for block in db.calendar_blocks.find(block_query):
        start = _parse_slot(block.get("start"))
        end = _parse_slot(block.get("end"))
        if start and end:
            busy_ranges.append((start, end))

    return busy_ranges


def is_slot_available(
    slot_start: str | datetime,
    slot_end: str | datetime,
    exclude_appointment_id: str | None = None,
    doctor_id: str | None = None,
) -> bool:
    """Return whether a slot is currently free in the internal calendar."""
    start = _parse_slot(slot_start)
    end = _parse_slot(slot_end)
    if not start or not end or end <= start:
        return False

    if start.weekday() >= 5:
        return False

    day_start, day_end = _business_window(start)
    if start < day_start or end > day_end:
        return False

    for busy_start, busy_end in _get_busy_ranges(
        start, end, exclude_appointment_id, doctor_id
    ):
        if _ranges_overlap(start, end, busy_start, busy_end):
            return False

    return True


def _find_next_available_slot(
    within_hours: int, doctor_id: str | None = None
) -> tuple[str | None, str | None]:
    """Return the next available internal calendar slot."""
    tz = _timezone()
    window_start = datetime.now(tz)
    window_end = window_start + timedelta(hours=within_hours)
    busy_ranges = _get_busy_ranges(window_start, window_end, doctor_id=doctor_id)

    current = _round_up_to_slot(window_start)
    duration = _slot_duration()

    while current < window_end:
        if current.weekday() >= 5:
            current = _next_business_start(current + timedelta(days=1))
            continue

        day_start, day_end = _business_window(current)
        if current < day_start:
            current = day_start

        slot_start = _round_up_to_slot(current)
        slot_end = slot_start + duration

        if slot_end > day_end or slot_end > window_end:
            current = _next_business_start(current + timedelta(days=1))
            continue

        if not any(
            _ranges_overlap(slot_start, slot_end, busy_start, busy_end)
            for busy_start, busy_end in busy_ranges
        ):
            return slot_start.isoformat(), slot_end.isoformat()

        current = slot_end

    return None, None


def _find_next_available_slot_at_time(
    within_hours: int,
    preferred_hour: int,
    preferred_minute: int = 0,
    doctor_id: str | None = None,
) -> tuple[str | None, str | None]:
    """Return the next free slot matching a requested clock time."""
    tz = _timezone()
    window_start = datetime.now(tz)
    window_end = window_start + timedelta(hours=within_hours)
    duration = _slot_duration()

    current_day = window_start.date()
    while datetime.combine(current_day, time.min, tzinfo=tz) < window_end:
        candidate = datetime.combine(
            current_day, time(preferred_hour, preferred_minute), tzinfo=tz
        )
        slot_end = candidate + duration

        if candidate >= window_start and slot_end <= window_end and is_slot_available(
            candidate,
            slot_end,
            doctor_id=doctor_id,
        ):
            return candidate.isoformat(), slot_end.isoformat()

        current_day += timedelta(days=1)

    return None, None


async def get_next_available_slot(
    within_hours: int, doctor_id: str | None = None
) -> tuple[str | None, str | None]:
    """Find the next free appointment slot from the internal calendar."""
    return await asyncio.to_thread(_find_next_available_slot, within_hours, doctor_id)


async def get_next_available_slot_at_time(
    within_hours: int,
    preferred_hour: int,
    preferred_minute: int = 0,
    doctor_id: str | None = None,
) -> tuple[str | None, str | None]:
    """Find the next free appointment slot at a requested clock time."""
    return await asyncio.to_thread(
        _find_next_available_slot_at_time,
        within_hours,
        preferred_hour,
        preferred_minute,
        doctor_id,
    )


def create_calendar_event(state: dict) -> str:
    """Record an internal calendar audit event."""
    db = get_database()

    event_data = {
        "appointment_id": state.get("appointment_id"),
        "patient_id": state.get("patient_id"),
        "user_id": state.get("user_id"),
        "patient_name": state.get("patient_name"),
        "patient_email": state.get("patient_email"),
        "symptoms": state.get("symptoms") or [],
        "severity": state.get("severity"),
        "slot_start": state.get("available_slot") or state.get("slot_start"),
        "slot_end": state.get("slot_end"),
        "doctor_name": state.get("doctor_name"),
        "provider": "internal",
        "created_at": now_utc(),
    }

    result = db.calendar_events.insert_one(event_data)
    return str(result.inserted_id)
