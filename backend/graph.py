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
    # ... rest of the graph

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


async def run_graph(payload: dict) -> dict:
    """Run the compiled graph and return the final state as a plain dict."""
    state = build_state(payload)
    try:
        final_state = await graph.ainvoke(state)
        return dict(final_state)
    except Exception as exc:
        state["error"] = str(exc)
        state["confirmed"] = False
        state["response"] = (
            "We ran into an unexpected error while processing your request."
        )
        return dict(state)
