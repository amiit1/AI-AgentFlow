from __future__ import annotations

from langgraph.graph import END, StateGraph

from agents import (
    decision_engine,
    intake_agent,
    memory_agent,
    scheduling_agent,
    triage_agent,
    general_agent,
)
from state import AppointmentState, build_state

GRAPH_TOPOLOGY = {
    "nodes": [
        {"id": "intake", "label": "Intake", "description": "Extract intent and patient details."},
        {"id": "general", "label": "General", "description": "Answer general clinic or doctor questions."},
        {"id": "triage", "label": "Triage", "description": "Assess symptom severity."},
        {"id": "memory", "label": "Memory", "description": "Load patient history and context."},
        {"id": "scheduling", "label": "Scheduling", "description": "Find doctors, slots, and booking draft."},
        {"id": "decision", "label": "Decision", "description": "Confirm booking or urgent guidance."},
        {"id": "end", "label": "End", "description": "Return the final response."},
    ],
    "edges": [
        {"from": "intake", "to": "general", "condition": "general or doctor discovery"},
        {"from": "intake", "to": "triage", "condition": "booking or symptoms"},
        {"from": "general", "to": "end", "condition": "answered"},
        {"from": "triage", "to": "memory", "condition": "triaged"},
        {"from": "memory", "to": "decision", "condition": "urgent"},
        {"from": "memory", "to": "scheduling", "condition": "routine booking"},
        {"from": "memory", "to": "end", "condition": "error"},
        {"from": "scheduling", "to": "decision", "condition": "ready to decide"},
        {"from": "scheduling", "to": "end", "condition": "needs patient choice"},
        {"from": "decision", "to": "end", "condition": "completed"},
    ],
}


def _build_graph():
    """Build and compile the LangGraph state machine."""
    workflow = StateGraph(AppointmentState)
    workflow.add_node("intake", intake_agent)
    workflow.add_node("general", general_agent)
    workflow.add_node("triage", triage_agent)
    workflow.add_node("memory", memory_agent)
    workflow.add_node("scheduling", scheduling_agent)
    workflow.add_node("decision", decision_engine)

    workflow.set_entry_point("intake")

    def route_after_intake(state: AppointmentState) -> str:
        """Route based on intent."""
        if state.get("intent") in {"general", "doctor_discovery"}:
            return "general"
        return "triage"

    workflow.add_conditional_edges(
        "intake",
        route_after_intake,
        {
            "general": "general",
            "triage": "triage",
        },
    )
    workflow.add_edge("general", END)

    workflow.add_edge("triage", "memory")

    def route_after_memory(state: AppointmentState) -> str:
        """Route based on severity and error state after memory lookup."""
        if state.get("error"):
            return END
        if state.get("severity") == "urgent":
            return "decision"
        return "scheduling"

    workflow.add_conditional_edges(
        "memory",
        route_after_memory,
        {
            "decision": "decision",
            "scheduling": "scheduling",
            END: END,
        },
    )
    def route_after_scheduling(state: AppointmentState) -> str:
        """Pause before booking when the patient needs to choose a doctor."""
        if state.get("skip_decision"):
            return END
        if state.get("doctors") and state.get("next_question") and not state.get("selected_doctor_id"):
            return END
        return "decision"

    workflow.add_conditional_edges(
        "scheduling",
        route_after_scheduling,
        {
            "decision": "decision",
            END: END,
        },
    )
    workflow.add_edge("decision", END)

    return workflow.compile()


graph = _build_graph()


def get_graph_topology() -> dict:
    """Return a serializable description of the workflow topology."""
    return GRAPH_TOPOLOGY


def _infer_graph_trace(final_state: AppointmentState) -> list[str]:
    """Infer the executed path from the final graph state."""
    trace = ["intake"]

    if final_state.get("intent") in {"general", "doctor_discovery"}:
        return [*trace, "general", "end"]

    trace.extend(["triage", "memory"])

    if final_state.get("error"):
        return [*trace, "end"]

    if final_state.get("severity") == "urgent":
        return [*trace, "decision", "end"]

    trace.append("scheduling")
    if final_state.get("skip_decision"):
        return [*trace, "end"]
    if (
        final_state.get("doctors")
        and final_state.get("next_question")
        and not final_state.get("selected_doctor_id")
    ):
        return [*trace, "end"]

    return [*trace, "decision", "end"]


async def run_graph(payload: dict) -> dict:
    """Run the compiled graph and return the final state as a plain dict."""
    state = build_state(payload)
    try:
        final_state = await graph.ainvoke(state)
        result = dict(final_state)
        result["graph_trace"] = _infer_graph_trace(final_state)
        result["graph_topology"] = get_graph_topology()
        return result
    except Exception as exc:
        state["error"] = str(exc)
        state["confirmed"] = False
        state["response"] = (
            "We ran into an unexpected error while processing your request."
        )
        state["graph_trace"] = _infer_graph_trace(state)
        state["graph_topology"] = get_graph_topology()
        return dict(state)
