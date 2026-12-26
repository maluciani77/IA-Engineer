from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
import os

@tool
def basic_data_validation(text: str) -> str:
    """Valida que el texto de investigación tenga contenido y calcula métricas simples."""
    words = len(text.split())
    chars = len(text)
    return f"Validación básica: {words} palabras, {chars} caracteres. Texto no vacío: {bool(text.strip())}."

def run_analyst(state):
    request = state.get("user_request", "")
    research = state.get("research_result", "")
    feedback = state.get("supervisor_feedback", "")
    validation = basic_data_validation.invoke({"text": research})
    llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    response = llm.invoke([
        SystemMessage(content=(
            "Eres un agente analista. Trabaja sobre la evidencia recibida: realiza análisis, "
            "cálculos o clasificación según corresponda. No agregues hechos externos no respaldados. "
            "Explicita supuestos, incertidumbres y conclusiones. Usa la validación técnica como apoyo."
        )),
        HumanMessage(content=f"Solicitud: {request}\nInvestigación: {research}\nHerramienta: {validation}\nFeedback del supervisor: {feedback}")
    ])
    return {"analysis_result": response.content, "supervisor_feedback": ""}
