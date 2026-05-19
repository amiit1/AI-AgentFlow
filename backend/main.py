from __future__ import annotations

from contextlib import asynccontextmanager
import asyncio
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from config.settings import get_settings, validate_settings
from graph import run_graph
from services.firebase import verify_id_token, get_firestore_client


class WebhookRequest(BaseModel):
    """Payload received from the n8n webhook."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., examples=["session-123"])
    message: str = Field(..., examples=["Hi, I have a mild cold."])
    patient_id: Optional[str] = Field(None, examples=["PAT-1001"])
    id_token: Optional[str] = Field(
        default=None,
        examples=["firebase_id_token"],
        description="Optional Firebase ID token for authenticated requests.",
    )


class ChatRequest(BaseModel):
    """Payload for direct chat requests."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., examples=["session-123"])
    message: str = Field(..., examples=["I have a mild headache."])
    patient_id: Optional[str] = Field(None, examples=["PAT-1001"])
    id_token: Optional[str] = Field(
        default=None,
        examples=["firebase_id_token"],
        description="Optional Firebase ID token for authenticated requests.",
    )
    message_log: Optional[List[str]] = Field(
        default=None,
        examples=[["Hello", "How can we help you today?"]],
    )


class ChatResponse(BaseModel):
    """Standard response for booking endpoints."""

    model_config = ConfigDict(extra="forbid")

    response: str = Field(..., examples=["Your appointment is confirmed for 2026-05-10T10:00:00+05:30 with Dr. Anika Rao."])
    confirmed: bool = Field(..., examples=[True])
    slot: Optional[str] = Field(None, examples=["2026-05-10T10:00:00+05:30"])


class DoctorInfo(BaseModel):
    """Doctor information for listing."""

    id: str
    full_name: str
    specialization: str
    experience_years: int
    is_available: bool


class DoctorsListResponse(BaseModel):
    """Response for doctors list endpoint."""

    doctors: List[DoctorInfo]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Validate settings on startup."""
    await asyncio.to_thread(validate_settings)
    yield


app = FastAPI(title="Healthcare Appointment Booking", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _resolve_user_id(request: Request, payload_token: Optional[str]) -> Optional[str]:
    """Resolve a Firebase user ID from Authorization header or body token."""
    token = payload_token
    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()

    if not token:
        return None

    try:
        claims = verify_id_token(token)
        return claims.get("uid")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid Firebase ID token: {exc}",
        ) from exc


@app.post("/webhook", response_model=ChatResponse)
async def webhook(request: Request, payload: WebhookRequest) -> ChatResponse:
    """Handle webhook requests from n8n with header-based authentication."""
    settings = get_settings()
    secret = request.headers.get("x-webhook-secret")
    if secret != settings.n8n_webhook_secret:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")

    user_id = _resolve_user_id(request, payload.id_token)

    state_payload = {
        "session_id": payload.session_id,
        "patient_id": payload.patient_id,
        "user_id": user_id,
        "message_log": [payload.message],
    }

    try:
        result = await run_graph(state_payload)
        return ChatResponse(
            response=result.get("response", ""),
            confirmed=bool(result.get("confirmed", False)),
            slot=result.get("available_slot"),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/chat", response_model=ChatResponse)
async def chat(request: Request, payload: ChatRequest) -> ChatResponse:
    """Handle direct patient chat requests without webhook authentication."""
    message_log = list(payload.message_log or [])
    message_log.append(payload.message)

    user_id = _resolve_user_id(request, payload.id_token)

    state_payload = {
        "session_id": payload.session_id,
        "patient_id": payload.patient_id,
        "user_id": user_id,
        "message_log": message_log,
    }

    try:
        result = await run_graph(state_payload)
        return ChatResponse(
            response=result.get("response", ""),
            confirmed=bool(result.get("confirmed", False)),
            slot=result.get("available_slot"),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/health")
def health() -> dict:
    """Basic health check endpoint."""
    return {"status": "ok", "version": "1.0.0"}


@app.get("/doctors", response_model=DoctorsListResponse)
def get_doctors(specialization: Optional[str] = None) -> DoctorsListResponse:
    """Get available doctors, optionally filtered by specialization."""
    try:
        db = get_firestore_client()
        doctors_ref = db.collection("doctors")
        
        # Query doctors
        if specialization:
            query = doctors_ref.where("specialization", "==", specialization).where("is_available", "==", True)
        else:
            query = doctors_ref.where("is_available", "==", True)
        
        docs = query.stream()
        doctors = []
        for doc in docs:
            data = doc.to_dict()
            doctors.append(
                DoctorInfo(
                    id=doc.id,
                    full_name=data.get("full_name", ""),
                    specialization=data.get("specialization", ""),
                    experience_years=data.get("experience_years", 0),
                    is_available=data.get("is_available", False),
                )
            )
        
        return DoctorsListResponse(doctors=doctors)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch doctors: {str(exc)}") from exc
