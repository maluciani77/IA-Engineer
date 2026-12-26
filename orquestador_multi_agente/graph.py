from typing import Literal
from langgraph.graph import StateGraph, START, END
from state import AgentState
from supervisor import run_supervisor
from agents.research_agent import run_researcher
from agents.analyst_agent import run_analyst

def route_supervisor(state) -> Literal["researcher", "analyst", "finish"]:
    # Fallback determinista además de la decisión LLM.
    if state.get("next_agent") == "finish" or state.get("task_completed"):
        return "finish"
    if state.get("next_agent") in ("researcher", "analyst"):
        return state["next_agent"]
    if not state.get("research_result"):
        return "researcher"
    return "analyst"

def build_graph():
    builder = StateGraph(AgentState)
    builder.add_node("supervisor", run_supervisor)
    builder.add_node("researcher", run_researcher)
    builder.add_node("analyst", run_analyst)
    builder.add_edge(START, "supervisor")
    builder.add_conditional_edges("supervisor", route_supervisor, {
        "researcher": "researcher", "analyst": "analyst", "finish": END
    })
    builder.add_edge("researcher", "supervisor")
    builder.add_edge("analyst", "supervisor")
    return builder.compile()

graph = build_graph()
