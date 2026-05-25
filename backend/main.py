from __future__ import annotations

from contextlib import asynccontextmanager
import asyncio
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware

from pydantic import BaseModel, ConfigDict, Field

from config.settings import get_settings, validate_settings
from graph import get_graph_topology, run_graph
from services.auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    public_user,
    register_user,
)
from services import calendar
from services.mongo import ensure_indexes, get_database, now_utc, oid, serialize_doc


class WebhookRequest(BaseModel):
    """Payload received from the n8n webhook."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., examples=["session-123"])
    message: str = Field(..., examples=["Hi, I have a mild cold."])
    patient_id: Optional[str] = Field(None, examples=["PAT-1001"])
    requested_specialization: Optional[str] = Field(None, examples=["Cardiology"])
    requested_doctor_id: Optional[str] = Field(None, examples=["doc-123"])


class ChatRequest(BaseModel):
    """Payload for direct chat requests."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., examples=["session-123"])
    message: str = Field(..., examples=["I have a mild headache."])
    patient_id: Optional[str] = Field(None, examples=["PAT-1001"])
    requested_specialization: Optional[str] = Field(None, examples=["Cardiology"])
    requested_doctor_id: Optional[str] = Field(None, examples=["doc-123"])
    message_log: Optional[List[str]] = Field(
        default=None,
        examples=[["Hello", "How can we help you today?"]],
    )


class ChatMessageRecord(BaseModel):
    """Persisted chat message returned to the frontend."""

    role: str
    content: str
    created_at: Optional[str] = None


class ChatHistoryResponse(BaseModel):
    """Stored chat history for one user session."""

    session_id: str
    messages: list[ChatMessageRecord]


class ChatSessionSummary(BaseModel):
    """Summary row for a stored chat session."""

    session_id: str
    title: str
    updated_at: Optional[str] = None
    message_count: int = 0


class ChatSessionsResponse(BaseModel):
    """Stored chat sessions for the current user."""

    sessions: list[ChatSessionSummary]


class GraphNodeInfo(BaseModel):
    """LangGraph node metadata for frontend visualization."""

    id: str
    label: str
    description: str = ""


class GraphEdgeInfo(BaseModel):
    """LangGraph edge metadata for frontend visualization."""

    from_: str = Field(..., alias="from")
    to: str
    condition: str = ""


class GraphTopologyResponse(BaseModel):
    """Serializable LangGraph topology."""

    nodes: list[GraphNodeInfo]
    edges: list[GraphEdgeInfo]


class ChatResponse(BaseModel):
    """Standard response for booking endpoints."""

    model_config = ConfigDict(extra="forbid")

    response: str = Field(
        ...,
        examples=[
            "Your appointment is confirmed for 2026-05-10T10:00:00+05:30 with Dr. Anika Rao."
        ],
    )
    confirmed: bool = Field(..., examples=[True])
    slot: Optional[str] = Field(None, examples=["2026-05-10T10:00:00+05:30"])
    doctors: Optional[List[DoctorInfo]] = Field(None)
    intent: Optional[str] = None
    severity: Optional[str] = None
    missing_fields: List[str] = Field(default_factory=list)
    next_question: Optional[str] = None
    appointment_preview: Optional[dict] = None
    selected_doctor_id: Optional[str] = None
    graph_trace: list[str] = Field(default_factory=list)
    graph_topology: GraphTopologyResponse = Field(
        default_factory=lambda: GraphTopologyResponse.model_validate(get_graph_topology())
    )


class DoctorInfo(BaseModel):
    """Doctor information for listing."""

    id: str
    full_name: str
    specialization: str
    experience_years: int
    is_available: bool
    bio: str | None = None
    languages: list[str] = Field(default_factory=list)
    clinic_days: list[str] = Field(default_factory=list)
    start_hour: int | None = None
    end_hour: int | None = None
    slot_minutes: int | None = None
    rating: float | None = None
    consultation_fee: int | None = None
    education: str | None = None
    avatar_seed: str | None = None


class DoctorsListResponse(BaseModel):
    """Response for doctors list endpoint."""

    doctors: List[DoctorInfo]


class AuthRequest(BaseModel):
    """Email/password auth payload."""

    model_config = ConfigDict(extra="forbid")

    email: str
    password: str = Field(..., min_length=8)


class AuthResponse(BaseModel):
    """Authenticated user response."""

    access_token: str
    token_type: str = "bearer"
    user: dict


class PatientProfileRequest(BaseModel):
    """Payload for updating a patient profile."""

    model_config = ConfigDict(extra="forbid")

    name: str = ""
    phone: str = ""
    medicalHistory: str = ""
    dateOfBirth: str = ""
    emergencyContact: str = ""
    allergies: str = ""
    chronicConditions: str = ""
    medications: str = ""
    priorSurgeries: str = ""
    notes: str = ""


class CalendarEvent(BaseModel):
    """Calendar event consumed by the frontend calendar."""

    id: str
    title: str
    start: str
    end: str | None = None
    status: str
    severity: str | None = None
    doctor_name: str | None = None
    patient_name: str | None = None


class CalendarEventsResponse(BaseModel):
    """Response for calendar events."""

    events: list[CalendarEvent]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Validate settings on startup."""
    await asyncio.to_thread(validate_settings)
    await asyncio.to_thread(ensure_indexes)
    yield


app = FastAPI(
    title="Healthcare Appointment Booking", version="1.0.0", lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _user_id(user: dict) -> str:
    """Return the current user's string id."""
    return str(user["_id"])


def _doctor_info(data: dict) -> DoctorInfo:
    """Build a DoctorInfo response from a serialized Mongo doctor."""
    return DoctorInfo(
        id=data.get("id", ""),
        full_name=data.get("full_name", ""),
        specialization=data.get("specialization", ""),
        experience_years=data.get("experience_years", 0),
        is_available=data.get("is_available", False),
        bio=data.get("bio"),
        languages=data.get("languages") or [],
        clinic_days=data.get("clinic_days") or [],
        start_hour=data.get("start_hour"),
        end_hour=data.get("end_hour"),
        slot_minutes=data.get("slot_minutes"),
        rating=data.get("rating"),
        consultation_fee=data.get("consultation_fee"),
        education=data.get("education"),
        avatar_seed=data.get("avatar_seed"),
    )


def _chat_response(result: dict) -> ChatResponse:
    """Build a structured chat response from graph state."""
    selected_doctor_id = None
    if not result.get("appointment_id"):
        selected_doctor_id = result.get("selected_doctor_id") or result.get("requested_doctor_id")

    return ChatResponse(
        response=result.get("response", ""),
        confirmed=bool(result.get("confirmed", False)),
        slot=result.get("available_slot"),
        doctors=result.get("doctors"),
        intent=result.get("intent"),
        severity=result.get("severity"),
        missing_fields=result.get("missing_fields") or [],
        next_question=result.get("next_question"),
        appointment_preview=result.get("appointment_preview"),
        selected_doctor_id=selected_doctor_id,
        graph_trace=result.get("graph_trace") or [],
        graph_topology=result.get("graph_topology") or get_graph_topology(),
    )


def _profile_prefill(user_id: str) -> dict:
    """Return known patient fields for chat intake prefill."""
    profile = get_database().patients.find_one({"user_id": user_id}) or {}
    history = profile.get("history") or []
    context_parts = [
        f"User id: {user_id}",
        f"Name: {profile.get('name') or 'unknown'}",
        f"Email: {profile.get('email') or 'unknown'}",
        f"Phone: {profile.get('phone') or 'unknown'}",
    ]
    hidden_keys = {"_id", "user_id", "name", "email", "phone", "history"}
    for key, value in profile.items():
        if key in hidden_keys or value in (None, "", []):
            continue
        label = key.replace("_", " ").replace("medicalHistory", "medical history").title()
        context_parts.append(f"{label}: {value}")
    if history:
        context_parts.append("Medical history:")
        for entry in history[-5:]:
            if not isinstance(entry, dict):
                context_parts.append(f"- {entry}")
                continue
            details = [
                str(entry.get("date") or "unknown date"),
                str(entry.get("doctor") or entry.get("provider") or "unknown source"),
            ]
            for key, value in entry.items():
                if key in {"date", "doctor", "provider"} or value in (None, "", []):
                    continue
                details.append(f"{key.replace('_', ' ')}: {value}")
            context_parts.append(f"- {'; '.join(details)}")
    return {
        "patient_name": profile.get("name"),
        "patient_email": profile.get("email"),
        "patient_phone": profile.get("phone"),
        "profile_context": "\n".join(context_parts),
    }


def _appointment_context(user_id: str, limit: int = 5) -> str:
    """Return a concise appointment summary for agent context."""
    db = get_database()
    lines: list[str] = []
    docs = db.appointments.find({"user_id": user_id}).sort("created_at", -1).limit(limit)
    for doc in docs:
        data = serialize_doc(doc) or {}
        lines.append(
            "Appointment "
            f"{data.get('id')}: {data.get('status') or 'unknown'}; "
            f"{data.get('slot_start') or 'no slot'}"
            f"{(' to ' + data.get('slot_end')) if data.get('slot_end') else ''}; "
            f"doctor: {data.get('doctor_name') or 'unknown'}; "
            f"symptoms: {', '.join(data.get('symptoms') or []) if isinstance(data.get('symptoms'), list) else data.get('symptoms') or 'none'}"
        )
    return "\n".join(lines) if lines else "No existing appointment records."


def _stored_chat_messages(user_id: str, session_id: str) -> list[dict]:
    """Return persisted messages for a chat session."""
    doc = get_database().chat_sessions.find_one({"user_id": user_id, "session_id": session_id})
    return list((doc or {}).get("messages") or [])


def _chat_session_title(messages: list[dict], session_id: str) -> str:
    """Build a short display title from the first user message."""
    for message in messages:
        if message.get("role") == "user":
            content = str(message.get("content") or "").strip()
            if content:
                return content[:48] + ("..." if len(content) > 48 else "")
    return f"Chat {session_id[-6:]}"


def _stored_chat_sessions(user_id: str, limit: int = 20) -> list[dict]:
    """Return chat session summaries for a user."""
    db = get_database()
    sessions: list[dict] = []
    docs = db.chat_sessions.find({"user_id": user_id}).sort("updated_at", -1).limit(limit)
    for doc in docs:
        messages = list(doc.get("messages") or [])
        updated_at = doc.get("updated_at")
        sessions.append(
            {
                "session_id": str(doc.get("session_id") or ""),
                "title": _chat_session_title(messages, str(doc.get("session_id") or "")),
                "updated_at": updated_at.isoformat()
                if hasattr(updated_at, "isoformat")
                else updated_at,
                "message_count": len(messages),
            }
        )
    return sessions


def _stored_booking_draft(user_id: str, session_id: str) -> dict | None:
    """Return the active booking draft for a chat session."""
    doc = get_database().chat_sessions.find_one({"user_id": user_id, "session_id": session_id})
    draft = (doc or {}).get("booking_draft")
    return draft if isinstance(draft, dict) else None


def _append_chat_messages(user_id: str, session_id: str, messages: list[dict]) -> None:
    """Append chat messages to the current session transcript."""
    if not messages:
        return
    db = get_database()
    now = now_utc()
    db.chat_sessions.update_one(
        {"user_id": user_id, "session_id": session_id},
        {
            "$set": {"updated_at": now},
            "$setOnInsert": {"created_at": now, "user_id": user_id, "session_id": session_id},
            "$push": {"messages": {"$each": messages}},
        },
        upsert=True,
    )


def _store_booking_draft(user_id: str, session_id: str, draft: dict | None) -> None:
    """Persist or clear the proposed appointment awaiting chat confirmation."""
    db = get_database()
    update: dict = {"$set": {"updated_at": now_utc()}}
    if draft:
        update["$set"]["booking_draft"] = draft
    else:
        update["$unset"] = {"booking_draft": ""}
    db.chat_sessions.update_one(
        {"user_id": user_id, "session_id": session_id},
        update,
        upsert=True,
    )


def _appointment_slot_end(doc: dict) -> str | None:
    """Return stored slot end or derive it for older appointment records."""
    slot_end = doc.get("slot_end_ts") or doc.get("slot_end")
    if slot_end:
        return slot_end

    slot_start = doc.get("slot_start_ts") or doc.get("slot_start")
    if not slot_start:
        return None

    if hasattr(slot_start, "isoformat"):
        start_dt = slot_start
    else:
        start_dt = None
        try:
            start_dt = datetime.fromisoformat(str(slot_start))
        except ValueError:
            return None

    return (start_dt + timedelta(minutes=get_settings().clinic_slot_minutes)).isoformat()


def _release_duplicate_pending_holds(
    db, user_id: str, appointment_id, appointment: dict
) -> None:
    """Cancel duplicate pending holds for the same user's exact appointment slot."""
    if appointment.get("status") not in {"pending", "calendar_conflict"}:
        return

    slot_filters: list[dict] = []
    if appointment.get("slot_start_ts") and appointment.get("slot_end_ts"):
        slot_filters.append(
            {
                "slot_start_ts": appointment["slot_start_ts"],
                "slot_end_ts": appointment["slot_end_ts"],
            }
        )
    if appointment.get("slot_start") and appointment.get("slot_end"):
        slot_filters.append(
            {
                "slot_start": appointment["slot_start"],
                "slot_end": appointment["slot_end"],
            }
        )

    if not slot_filters:
        return

    db.appointments.update_many(
        {
            "_id": {"$ne": appointment_id},
            "user_id": user_id,
            "status": "pending",
            "$or": slot_filters,
        },
        {
            "$set": {
                "status": "cancelled",
                "confirmed": False,
                "error": "Duplicate pending hold released during appointment confirmation",
                "updated_at": now_utc(),
            }
        },
    )


@app.post("/auth/register", response_model=AuthResponse)
async def auth_register(payload: AuthRequest) -> AuthResponse:
    """Register a user with email and password."""
    user = await asyncio.to_thread(register_user, payload.email, payload.password)
    token = create_access_token(str(user["_id"]), user["email"])
    return AuthResponse(access_token=token, user=public_user(user))


@app.post("/auth/login", response_model=AuthResponse)
async def auth_login(payload: AuthRequest) -> AuthResponse:
    """Authenticate a user with email and password."""
    user = await asyncio.to_thread(authenticate_user, payload.email, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = create_access_token(str(user["_id"]), user["email"])
    return AuthResponse(access_token=token, user=public_user(user))


@app.post("/auth/logout")
def auth_logout() -> dict:
    """Stateless token logout endpoint for frontend compatibility."""
    return {"status": "ok"}


@app.get("/auth/me")
def auth_me(current_user: dict = Depends(get_current_user)) -> dict:
    """Return the current authenticated user."""
    return {"user": public_user(current_user)}


@app.post("/webhook", response_model=ChatResponse)
async def webhook(request: Request, payload: WebhookRequest) -> ChatResponse:
    """Handle webhook requests from n8n with header-based authentication."""
    settings = get_settings()
    if not settings.n8n_webhook_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Webhook integration is disabled",
        )

    secret = request.headers.get("x-webhook-secret")
    if secret != settings.n8n_webhook_secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized"
        )

    user_id = None
    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        current_user = get_current_user(request)
        user_id = _user_id(current_user)

    state_payload = {
        "session_id": payload.session_id,
        "patient_id": user_id or payload.patient_id,
        "requested_specialization": payload.requested_specialization,
        "requested_doctor_id": payload.requested_doctor_id,
        "user_id": user_id,
        "message_log": [payload.message],
    }

    try:
        result = await run_graph(state_payload)
        return _chat_response(result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest, current_user: dict = Depends(get_current_user)
) -> ChatResponse:
    """Handle direct authenticated patient chat requests."""
    user_id = _user_id(current_user)
    stored_messages = await asyncio.to_thread(
        _stored_chat_messages, user_id, payload.session_id
    )
    booking_draft = await asyncio.to_thread(
        _stored_booking_draft, user_id, payload.session_id
    )
    if stored_messages:
        message_log = [str(item.get("content") or "") for item in stored_messages]
    else:
        message_log = list(payload.message_log or [])
    message_log.append(payload.message)

    prefill = _profile_prefill(user_id)

    state_payload = {
        "session_id": payload.session_id,
        "patient_id": user_id,
        **prefill,
        "appointments_context": _appointment_context(user_id),
        "requested_specialization": payload.requested_specialization,
        "requested_doctor_id": payload.requested_doctor_id,
        "appointment_preview": booking_draft,
        "user_id": user_id,
        "message_log": message_log,
    }

    try:
        result = await run_graph(state_payload)
        response = _chat_response(result)
        next_draft = result.get("appointment_preview")
        if result.get("appointment_id") or not next_draft:
            next_draft = None
        await asyncio.to_thread(
            _append_chat_messages,
            user_id,
            payload.session_id,
            [
                {
                    "role": "user",
                    "content": payload.message,
                    "created_at": now_utc(),
                },
                {
                    "role": "assistant",
                    "content": response.next_question or response.response,
                    "created_at": now_utc(),
                },
            ],
        )
        await asyncio.to_thread(
            _store_booking_draft,
            user_id,
            payload.session_id,
            next_draft,
        )
        return response
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/chat/sessions", response_model=ChatSessionsResponse)
def get_chat_sessions(current_user: dict = Depends(get_current_user)) -> ChatSessionsResponse:
    """Return stored chat sessions for the authenticated user."""
    user_id = _user_id(current_user)
    sessions = _stored_chat_sessions(user_id)
    return ChatSessionsResponse(
        sessions=[ChatSessionSummary(**session) for session in sessions]
    )


@app.get("/chat/{session_id}/history", response_model=ChatHistoryResponse)
def get_chat_history(
    session_id: str, current_user: dict = Depends(get_current_user)
) -> ChatHistoryResponse:
    """Return stored chat messages for the authenticated user session."""
    user_id = _user_id(current_user)
    messages = _stored_chat_messages(user_id, session_id)
    return ChatHistoryResponse(
        session_id=session_id,
        messages=[
            ChatMessageRecord(
                role=str(item.get("role") or "assistant"),
                content=str(item.get("content") or ""),
                created_at=item.get("created_at").isoformat()
                if hasattr(item.get("created_at"), "isoformat")
                else item.get("created_at"),
            )
            for item in messages
        ],
    )


@app.get("/health")
def health() -> dict:
    """Basic health check endpoint."""
    return {"status": "ok", "version": "1.0.0"}


@app.get("/doctors", response_model=DoctorsListResponse)
def get_doctors(specialization: Optional[str] = None) -> DoctorsListResponse:
    """Get available doctors, optionally filtered by specialization."""
    try:
        db = get_database()
        query = {"is_available": True}
        if specialization:
            query["specialization"] = specialization

        doctors = []
        for doc in db.doctors.find(query):
            data = serialize_doc(doc) or {}
            doctors.append(_doctor_info(data))

        return DoctorsListResponse(doctors=doctors)
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Failed to fetch doctors: {str(exc)}"
        ) from exc


@app.get("/appointments/me")
def get_my_appointments(current_user: dict = Depends(get_current_user)) -> dict:
    """Return appointments for the current user."""
    user_id = _user_id(current_user)
    db = get_database()
    appointments = [
        serialize_doc(doc) or {}
        for doc in db.appointments.find({"user_id": user_id}).sort("slot_start", -1)
    ]
    return {"appointments": appointments}


@app.get("/calendar/events", response_model=CalendarEventsResponse)
def get_calendar_events(current_user: dict = Depends(get_current_user)) -> CalendarEventsResponse:
    """Return current user's appointments as calendar events."""
    user_id = _user_id(current_user)
    db = get_database()
    docs = db.appointments.find(
        {
            "user_id": user_id,
            "status": {"$in": ["pending", "confirmed", "calendar_conflict"]},
            "slot_start": {"$ne": None},
        }
    ).sort("slot_start", 1)

    events: list[CalendarEvent] = []
    for doc in docs:
        data = serialize_doc(doc) or {}
        doctor_name = data.get("doctor_name") or "Doctor"
        status_value = data.get("status") or "pending"
        severity = data.get("severity")
        title = f"{doctor_name} - {status_value.title()}"
        events.append(
            CalendarEvent(
                id=data.get("id", ""),
                title=title,
                start=data.get("slot_start"),
                end=data.get("slot_end"),
                status=status_value,
                severity=severity,
                doctor_name=data.get("doctor_name"),
                patient_name=data.get("patient_name"),
            )
        )

    return CalendarEventsResponse(events=events)


@app.patch("/appointments/{appointment_id}/confirm")
def confirm_appointment(
    appointment_id: str, current_user: dict = Depends(get_current_user)
) -> dict:
    """Confirm the current user's pending appointment."""
    user_id = _user_id(current_user)
    db = get_database()
    try:
        appointment_oid = oid(appointment_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid appointment id") from exc

    doc = db.appointments.find_one(
        {
            "_id": appointment_oid,
            "user_id": user_id,
            "status": {"$in": ["pending", "confirmed", "calendar_conflict"]},
        }
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Appointment not found")

    slot_start = doc.get("slot_start_ts") or doc.get("slot_start")
    slot_end = _appointment_slot_end(doc)
    if not slot_start or not slot_end:
        raise HTTPException(
            status_code=400,
            detail="Appointment is missing its scheduled time. Please book another appointment.",
        )

    _release_duplicate_pending_holds(db, user_id, appointment_oid, doc)

    if not calendar.is_slot_available(
        slot_start,
        slot_end,
        exclude_appointment_id=appointment_id,
        doctor_id=doc.get("doctor_id"),
    ):
        db.appointments.update_one(
            {"_id": appointment_oid, "user_id": user_id},
            {
                "$set": {
                    "status": "calendar_conflict",
                    "confirmed": False,
                    "error": "Slot is no longer available",
                    "updated_at": now_utc(),
                }
            },
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This slot is no longer available. Please book another appointment.",
        )

    db.appointments.update_one(
        {"_id": appointment_oid, "user_id": user_id},
        {
            "$set": {
                "status": "confirmed",
                "confirmed": True,
                "confirmed_at": now_utc(),
                "error": None,
                "updated_at": now_utc(),
            }
        },
    )

    calendar.create_calendar_event(
        {
            "appointment_id": appointment_id,
            "patient_id": doc.get("patient_id"),
            "user_id": doc.get("user_id"),
            "patient_name": doc.get("patient_name"),
            "patient_email": doc.get("patient_email"),
            "symptoms": doc.get("symptoms") or [],
            "severity": doc.get("severity"),
            "available_slot": doc.get("slot_start"),
            "slot_end": doc.get("slot_end") or slot_end,
            "doctor_name": doc.get("doctor_name"),
        }
    )
    doc = db.appointments.find_one({"_id": appointment_oid, "user_id": user_id})
    return {"appointment": serialize_doc(doc)}


@app.get("/patients/me")
def get_my_profile(current_user: dict = Depends(get_current_user)) -> dict:
    """Return the current user's patient profile."""
    user_id = _user_id(current_user)
    db = get_database()
    profile = db.patients.find_one({"user_id": user_id})
    if not profile:
        profile = {
            "user_id": user_id,
            "email": current_user["email"],
            "history": [],
            "created_at": now_utc(),
            "updated_at": now_utc(),
        }
        result = db.patients.insert_one(profile)
        profile["_id"] = result.inserted_id
    return {"profile": serialize_doc(profile)}


@app.put("/patients/me")
def update_my_profile(
    payload: PatientProfileRequest, current_user: dict = Depends(get_current_user)
) -> dict:
    """Update the current user's patient profile."""
    user_id = _user_id(current_user)
    db = get_database()
    existing = db.patients.find_one({"user_id": user_id}) or {}
    history = list(existing.get("history") or [])
    medical_history = payload.medicalHistory.strip()
    if medical_history and (
        not history or (history[-1].get("notes") or "").strip() != medical_history
    ):
        history.append(
            {
                "date": now_utc().date().isoformat(),
                "notes": medical_history,
                "doctor": "Self-Reported",
            }
        )

    db.patients.update_one(
        {"user_id": user_id},
        {
            "$set": {
                "user_id": user_id,
                "email": current_user["email"],
                "name": payload.name.strip(),
                "phone": payload.phone.strip(),
                "date_of_birth": payload.dateOfBirth.strip(),
                "emergency_contact": payload.emergencyContact.strip(),
                "allergies": payload.allergies.strip(),
                "chronic_conditions": payload.chronicConditions.strip(),
                "medications": payload.medications.strip(),
                "prior_surgeries": payload.priorSurgeries.strip(),
                "notes": payload.notes.strip(),
                "history": history,
                "updated_at": now_utc(),
            },
            "$setOnInsert": {"created_at": now_utc()},
        },
        upsert=True,
    )
    profile = db.patients.find_one({"user_id": user_id})
    return {"profile": serialize_doc(profile)}
