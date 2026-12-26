from typing import TypedDict, Literal, Annotated
from operator import add
from langgraph.graph import MessagesState

AgentName = Literal["researcher", "analyst", "finish"]

class AgentState(MessagesState, total=False):
    """Estado compartido: mensajes + resultados estructurados de cada agente."""
    user_request: str
    research_result: str
    analysis_result: str
    next_agent: AgentName
    task_completed: bool
    step_count: int
    supervisor_feedback: str
    final_answer: str
    sources: list[str]
