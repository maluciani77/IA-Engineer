from typing import Literal
from pydantic import BaseModel, Field
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import os

class SupervisorDecision(BaseModel):
    next_agent: Literal["researcher", "analyst", "finish"] = Field(
        description="Nodo siguiente: investigador, analista o finalización"
    )
    task_completed: bool = Field(description="True solamente cuando la respuesta final está lista")
    feedback: str = Field(description="Instrucciones breves de mejora para el siguiente especialista o síntesis")
    final_answer: str = Field(description="Respuesta final al usuario si next_agent es finish; si no, cadena vacía")

def run_supervisor(state):
    steps = state.get("step_count", 0) + 1
    request = state.get("user_request", "")
    research = state.get("research_result", "")
    analysis = state.get("analysis_result", "")
    # Parada segura: evita loops infinitos.
    if steps >= 5 and analysis:
        return {"next_agent": "finish", "task_completed": True,
                "step_count": steps, "final_answer":
                f"Síntesis (cierre por límite de iteraciones):\n\nInvestigación:\n{research}\n\nAnálisis:\n{analysis}",
                "supervisor_feedback": "Se alcanzó el máximo de pasos."}
    llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    structured = llm.with_structured_output(SupervisorDecision)
    decision = structured.invoke([
        SystemMessage(content=(
            "Eres el Supervisor de un sistema multi-agente. Orden habitual: researcher primero, "
            "analyst después y finish al final. Decide dinámicamente qué falta. "
            "Rúbrica: investigación relevante y con limitaciones declaradas; análisis conectado con la "
            "evidencia; respuesta útil, clara y sin afirmaciones inventadas. Si falta investigación, "
            "elige researcher. Si hay investigación pero falta análisis, elige analyst. Si ambos están "
            "suficientes, elige finish. Puedes devolver un especialista para refinarlo, pero evita loops. "
            "Si hay incertidumbre, comunícala en la síntesis."
        )),
        HumanMessage(content=f"Solicitud: {request}\nInvestigación: {research}\nAnálisis: {analysis}\nPasos: {steps}")
    ])
    return {"next_agent": decision.next_agent, "task_completed": decision.task_completed,
            "supervisor_feedback": decision.feedback, "final_answer": decision.final_answer,
            "step_count": steps}
