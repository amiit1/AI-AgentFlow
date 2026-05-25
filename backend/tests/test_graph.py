from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from graph import _infer_graph_trace, run_graph


class DummySettings:
    """Minimal settings stub for graph tests."""

    google_api_key = "test-key"
    default_doctor_name = "Dr. Test"


class DummyResponse:
    """Simple response object with a content attribute."""

    def __init__(self, content: str):
        """Initialize the dummy response with the provided content."""
        self.content = content


def test_graph_trace_for_general_intent():
    """General questions should route from intake to the general agent."""
    assert _infer_graph_trace({"intent": "general"}) == ["intake", "general", "end"]


@pytest.mark.asyncio
@patch("agents.intake.get_settings")
@patch("agents.intake.ChatGoogleGenerativeAI")
@patch("agents.triage.get_settings")
@patch("agents.triage.ChatGoogleGenerativeAI")
@patch("agents.memory.sheets.get_patient_history", return_value="No prior records found.")
@patch("agents.scheduling.get_settings")
@patch("agents.scheduling.get_next_available_slot", new_callable=AsyncMock)
@patch("agents.decision.sheets.write_appointment")
@patch("agents.decision.calendar.create_calendar_event")
@patch("agents.decision.notify.send_confirmation_email")
async def test_full_graph_low_severity(
    mock_notify,
    mock_calendar,
    mock_sheets,
    mock_get_slot,
    mock_scheduling_settings,
    mock_history,
    mock_triage_llm_class,
    mock_triage_settings,
    mock_intake_llm_class,
    mock_intake_settings,
):
    """End-to-end graph run for low severity booking."""
    mock_intake_settings.return_value = DummySettings()
    mock_triage_settings.return_value = DummySettings()
    mock_scheduling_settings.return_value = DummySettings()

    intake_llm = MagicMock()
    intake_llm.ainvoke = AsyncMock(
        return_value=DummyResponse(
            '{"name": "Anita Sharma", "email": "anita@email.com", '
            '"phone": "9800000000", "symptoms": ["mild cold"]}'
        )
    )
    mock_intake_llm_class.return_value = intake_llm

    triage_llm = MagicMock()
    triage_llm.ainvoke = AsyncMock(return_value=DummyResponse("low"))
    mock_triage_llm_class.return_value = triage_llm

    mock_get_slot.return_value = (
        "2026-05-10T10:00:00+05:30",
        "2026-05-10T10:30:00+05:30",
    )

    payload = {
        "session_id": "session-1",
        "patient_id": "PAT-1",
        "message_log": [
            "Hi, I'm Anita Sharma, anita@email.com, 9800000000. I have a mild cold."
        ],
    }

    result = await run_graph(payload)

    assert result["severity"] == "low"
    assert result["confirmed"] is True
    assert "2026-05-10T10:00:00+05:30" in result["response"]
    assert result["graph_trace"] == [
        "intake",
        "triage",
        "memory",
        "scheduling",
        "decision",
        "end",
    ]
    assert result["graph_topology"]["nodes"]


@pytest.mark.asyncio
@patch("agents.intake.get_settings")
@patch("agents.intake.ChatGoogleGenerativeAI")
@patch("agents.triage.get_settings")
@patch("agents.triage.ChatGoogleGenerativeAI")
@patch("agents.memory.sheets.get_patient_history", return_value="No prior records found.")
async def test_full_graph_urgent(
    mock_history,
    mock_triage_llm_class,
    mock_triage_settings,
    mock_intake_llm_class,
    mock_intake_settings,
):
    """End-to-end graph run for urgent severity guidance."""
    mock_intake_settings.return_value = DummySettings()
    mock_triage_settings.return_value = DummySettings()

    intake_llm = MagicMock()
    intake_llm.ainvoke = AsyncMock(
        return_value=DummyResponse(
            '{"name": null, "email": null, "phone": null, "symptoms": ["chest pain"]}'
        )
    )
    mock_intake_llm_class.return_value = intake_llm

    triage_llm = MagicMock()
    triage_llm.ainvoke = AsyncMock(return_value=DummyResponse("urgent"))
    mock_triage_llm_class.return_value = triage_llm

    payload = {
        "session_id": "session-urgent",
        "patient_id": None,
        "message_log": ["I have severe chest pain and can't breathe."],
    }

    result = await run_graph(payload)

    assert result["severity"] == "urgent"
    assert result["confirmed"] is False
    assert "emergency" in result["response"].lower()
    assert result["graph_trace"] == [
        "intake",
        "triage",
        "memory",
        "decision",
        "end",
    ]
