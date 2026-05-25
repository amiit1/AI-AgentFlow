from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from bson import ObjectId
import pytest

from agents.decision import decision_engine
from agents.decision import _is_confirmation_message as decision_is_confirmation
from agents.decision import _is_rejection_message as decision_is_rejection
from agents.intake import intake_agent
from agents.memory import memory_agent
from agents.scheduling import scheduling_agent
from agents.scheduling import _is_confirmation_message as scheduling_is_confirmation
from agents.triage import triage_agent


class DummySettings:
    """Minimal settings stub for agent tests."""

    google_api_key = "test-key"
    default_doctor_name = "Dr. Test"


class DummyResponse:
    """Simple response object with a content attribute."""

    def __init__(self, content: str):
        """Initialize the dummy response with the provided content."""
        self.content = content


class DummyDoctors:
    """Minimal doctors collection stub for scheduling tests."""

    def __init__(self, doctors: dict | list[dict]):
        self.doctors = doctors if isinstance(doctors, list) else [doctors]

    def find_one(self, query: dict):
        """Return the configured doctor for any ID lookup."""
        if "_id" in query:
            for doctor in self.doctors:
                if doctor.get("_id") == query["_id"]:
                    return doctor
        return None

    def find(self, query: dict):
        """Return available doctors for name lookup."""
        if query.get("is_available"):
            return [doctor for doctor in self.doctors if doctor.get("is_available")]
        return self.doctors


class DummyDatabase:
    """Minimal database stub for scheduling tests."""

    def __init__(self, doctors: dict | list[dict]):
        self.doctors = DummyDoctors(doctors)


def test_confirmation_matching_does_not_match_book_substrings():
    """Booking requests should not be mistaken for confirmation because of 'ok' in 'book'."""
    state = {"message_log": ["I want to book an appointment with Dr. Neha Joshi."]}

    assert scheduling_is_confirmation(state) is False
    assert decision_is_confirmation(state) is False


def test_confirmation_and_rejection_matching_expected_phrases():
    """Short confirmations and rejection phrases should still match as words."""
    assert scheduling_is_confirmation({"message_log": ["ok"]}) is True
    assert decision_is_confirmation({"message_log": ["book it"]}) is True
    assert decision_is_rejection({"message_log": ["No, change the time"]}) is True


@pytest.mark.asyncio
@patch("agents.intake.get_settings")
@patch("agents.intake.ChatGoogleGenerativeAI")
async def test_intake_agent_happy_path(mock_llm_class, mock_get_settings):
    """Intake agent parses structured JSON response correctly."""
    mock_get_settings.return_value = DummySettings()
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(
        return_value=DummyResponse(
            '{"name": "Anita Sharma", "email": "anita@email.com", '
            '"phone": "9800000000", "symptoms": ["mild cold"]}'
        )
    )
    mock_llm_class.return_value = mock_llm

    state = {"message_log": ["Hi, I am Anita."]}
    result = await intake_agent(state)

    assert result["patient_name"] == "Anita Sharma"
    assert result["patient_email"] == "anita@email.com"
    assert result["patient_phone"] == "9800000000"
    assert result["symptoms"] == ["mild cold"]


@pytest.mark.asyncio
@patch("agents.intake.get_settings")
@patch("agents.intake.ChatGoogleGenerativeAI")
async def test_intake_agent_malformed_json(mock_llm_class, mock_get_settings):
    """Intake agent reports an error when JSON is invalid."""
    mock_get_settings.return_value = DummySettings()
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(return_value=DummyResponse("not-json"))
    mock_llm_class.return_value = mock_llm

    state = {"message_log": ["Hello"]}
    result = await intake_agent(state)

    assert "error" in result


@pytest.mark.asyncio
@patch("agents.intake.get_settings")
@patch("agents.intake.ChatGoogleGenerativeAI")
async def test_intake_agent_keeps_booking_context(mock_llm_class, mock_get_settings):
    """Intake agent preserves booking intent when the user is answering a booking prompt."""
    mock_get_settings.return_value = DummySettings()
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(
        return_value=DummyResponse(
            '{"name": "Diwas Shrestha", "email": null, "phone": null, '
            '"symptoms": [], "intent": "general"}'
        )
    )
    mock_llm_class.return_value = mock_llm

    state = {
        "message_log": [
            "Hello",
            "What is your full name for the appointment record?",
            "Diwas Shrestha",
        ]
    }
    result = await intake_agent(state)

    assert result["patient_name"] == "Diwas Shrestha"
    assert result["intent"] == "booking"


@pytest.mark.asyncio
@patch("agents.intake.get_settings")
@patch("agents.intake.ChatGoogleGenerativeAI")
async def test_intake_agent_treats_eye_issue_as_booking_symptom(
    mock_llm_class, mock_get_settings
):
    """Eye complaints should enter the booking flow even if the model omits symptoms."""
    mock_get_settings.return_value = DummySettings()
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(
        return_value=DummyResponse(
            '{"name": null, "email": null, "phone": null, '
            '"symptoms": [], "intent": "general"}'
        )
    )
    mock_llm_class.return_value = mock_llm

    result = await intake_agent({"message_log": ["i am having some eye issue"]})

    assert result["intent"] == "booking"
    assert "eye" in result["symptoms"]


@pytest.mark.asyncio
@patch("agents.triage.get_settings")
@patch("agents.triage.ChatGoogleGenerativeAI")
async def test_triage_agent_happy_path(mock_llm_class, mock_get_settings):
    """Triage agent returns the expected severity label."""
    mock_get_settings.return_value = DummySettings()
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(return_value=DummyResponse("urgent"))
    mock_llm_class.return_value = mock_llm

    state = {"symptoms": ["chest pain"]}
    result = await triage_agent(state)

    assert result["severity"] == "urgent"


@pytest.mark.asyncio
@patch("agents.triage.get_settings")
@patch("agents.triage.ChatGoogleGenerativeAI")
async def test_triage_agent_unknown_output_defaults_medium(mock_llm_class, mock_get_settings):
    """Triage agent defaults to medium on unknown output."""
    mock_get_settings.return_value = DummySettings()
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock(return_value=DummyResponse("unknown"))
    mock_llm_class.return_value = mock_llm

    state = {"symptoms": ["mild headache"]}
    result = await triage_agent(state)

    assert result["severity"] == "medium"


@pytest.mark.asyncio
@patch("agents.memory.sheets.get_patient_history", return_value="Prior visit notes")
async def test_memory_agent_happy_path(mock_history):
    """Memory agent fetches patient history from Sheets."""
    state = {"patient_id": "PAT-1"}
    result = await memory_agent(state)

    assert result["history"] == "Prior visit notes"
    mock_history.assert_called_once_with("PAT-1")


@pytest.mark.asyncio
async def test_memory_agent_missing_patient_id():
    """Memory agent sets default history when patient_id is missing."""
    state = {"patient_id": None}
    result = await memory_agent(state)

    assert result["history"] == "New patient - no prior records."


@pytest.mark.asyncio
@patch("agents.scheduling.get_settings")
@patch("agents.scheduling.get_next_available_slot", new_callable=AsyncMock)
async def test_scheduling_agent_happy_path(mock_get_slot, mock_get_settings):
    """Scheduling agent stores the first available slot."""
    mock_get_settings.return_value = DummySettings()
    mock_get_slot.return_value = (
        "2026-05-10T10:00:00+05:30",
        "2026-05-10T10:30:00+05:30",
    )

    state = {"severity": "low"}
    result = await scheduling_agent(state)

    assert result["available_slot"] == "2026-05-10T10:00:00+05:30"
    assert result["slot_end"] == "2026-05-10T10:30:00+05:30"
    assert result["doctor_name"]


@pytest.mark.asyncio
@patch("agents.scheduling.get_database")
@patch("agents.scheduling.get_next_available_slot", new_callable=AsyncMock)
async def test_scheduling_agent_selected_doctor_request_is_not_confirmation(
    mock_get_slot, mock_get_database
):
    """Doctor-card booking text should continue booking instead of hitting no-preview confirmation."""
    doctor_id = str(ObjectId())
    mock_get_database.return_value = DummyDatabase(
        {
            "_id": ObjectId(doctor_id),
            "full_name": "Dr. Neha Joshi",
            "specialization": "Ophthalmology",
            "experience_years": 9,
            "is_available": True,
        }
    )
    mock_get_slot.return_value = (
        "2026-05-10T10:00:00+05:30",
        "2026-05-10T10:30:00+05:30",
    )

    state = {
        "severity": "low",
        "requested_doctor_id": doctor_id,
        "message_log": ["I want to book an appointment with Dr. Neha Joshi."],
    }
    result = await scheduling_agent(state)

    assert result["doctor_name"] == "Dr. Neha Joshi"
    assert result["selected_doctor_id"] == doctor_id
    assert result["available_slot"] == "2026-05-10T10:00:00+05:30"
    assert "There is no appointment waiting" not in result.get("response", "")


@pytest.mark.asyncio
@patch("agents.scheduling.get_database")
@patch("agents.scheduling.get_next_available_slot_at_time", new_callable=AsyncMock)
async def test_scheduling_agent_resolves_requested_doctor_name_before_specialty(
    mock_get_slot_at_time, mock_get_database
):
    """A named doctor should win over accidental specialty matches in appointment text."""
    nabin_id = ObjectId()
    isha_id = ObjectId()
    mock_get_database.return_value = DummyDatabase(
        [
            {
                "_id": nabin_id,
                "full_name": "Dr. Nabin Thapa",
                "specialization": "Orthopedics",
                "experience_years": 13,
                "is_available": True,
            },
            {
                "_id": isha_id,
                "full_name": "Dr. Isha Pradhan",
                "specialization": "ENT",
                "experience_years": 9,
                "is_available": True,
            },
        ]
    )
    mock_get_slot_at_time.return_value = (
        "2026-05-25T13:00:00+05:30",
        "2026-05-25T13:30:00+05:30",
    )

    state = {
        "severity": "low",
        "message_log": ["I want to book an appointment with Dr Nabin Thapa for 1PM today"],
    }
    result = await scheduling_agent(state)

    assert result["doctor_name"] == "Dr. Nabin Thapa"
    assert result["selected_doctor_id"] == str(nabin_id)
    assert result["requested_specialization"] == "Orthopedics"
    mock_get_slot_at_time.assert_called_once()
    assert mock_get_slot_at_time.call_args.args[3] == str(nabin_id)


@pytest.mark.asyncio
@patch("agents.scheduling.get_next_available_slot")
@patch("agents.scheduling.get_next_available_slot_at_time")
async def test_scheduling_agent_restores_preview_when_user_supplies_missing_symptoms(
    mock_get_slot_at_time, mock_get_slot
):
    """Answering a missing-fields prompt should keep the existing proposed time."""
    state = {
        "severity": "medium",
        "message_log": ["just some back pain"],
        "appointment_preview": {
            "doctor_name": "Dr. Nabin Thapa",
            "doctor_id": "doctor-nabin",
            "slot_start": "2026-05-25T13:00:00+05:30",
            "slot_end": "2026-05-25T13:30:00+05:30",
            "severity": "low",
            "symptoms": [],
        },
        "symptoms": ["back pain"],
    }

    result = await scheduling_agent(state)

    assert result["doctor_name"] == "Dr. Nabin Thapa"
    assert result["available_slot"] == "2026-05-25T13:00:00+05:30"
    assert result["slot_end"] == "2026-05-25T13:30:00+05:30"
    assert result["symptoms"] == ["back pain"]
    mock_get_slot.assert_not_called()
    mock_get_slot_at_time.assert_not_called()


@pytest.mark.asyncio
@patch("agents.scheduling.get_settings")
@patch("agents.scheduling.get_next_available_slot", new_callable=AsyncMock)
async def test_scheduling_agent_no_slots(mock_get_slot, mock_get_settings):
    """Scheduling agent returns a message when no slots are available."""
    mock_get_settings.return_value = DummySettings()
    mock_get_slot.side_effect = [(None, None), (None, None)]

    state = {"severity": "medium"}
    result = await scheduling_agent(state)

    assert result["available_slot"] is None
    assert "No appointment slots" in result["response"]


@pytest.mark.asyncio
@patch("agents.decision.sheets.write_appointment")
@patch("agents.decision.calendar.create_calendar_event")
@patch("agents.decision.notify.send_confirmation_email")
async def test_decision_engine_happy_path(
    mock_notify, mock_calendar, mock_sheets
):
    """Decision engine confirms appointments and triggers service calls."""
    state = {
        "severity": "low",
        "available_slot": "2026-05-10T10:00:00+05:30",
        "slot_end": "2026-05-10T10:30:00+05:30",
        "patient_name": "Anita Sharma",
        "patient_email": "anita@email.com",
        "doctor_name": "Dr. Anika Rao",
    }

    result = await decision_engine(state)

    assert result["confirmed"] is True
    mock_sheets.assert_called_once()
    mock_calendar.assert_called_once()
    mock_notify.assert_called_once()


@pytest.mark.asyncio
async def test_decision_engine_urgent_case():
    """Decision engine rejects urgent cases with emergency guidance."""
    state = {"severity": "urgent"}
    result = await decision_engine(state)

    assert result["confirmed"] is False
    assert "medical emergency" in result["response"].lower()
