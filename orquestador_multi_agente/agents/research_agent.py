import os
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langchain_tavily import TavilySearch
from langchain_core.messages import HumanMessage, SystemMessage

@tool
def research_search(query: str) -> str:
    """Busca información externa sobre un tema. Usa Tavily si hay API key; si no, devuelve una búsqueda simulada claramente identificada."""
    if os.getenv("TAVILY_API_KEY"):
        search = TavilySearch(max_results=5)
        return str(search.invoke({"query": query}))
    return (
        "[MODO DEMO - búsqueda simulada] No se configuró TAVILY_API_KEY. "
        "La herramienta devuelve una referencia de ejemplo para demostrar la delegación. "
        "Consulta sugerida: buscar fuentes recientes, confiables y contrastadas sobre: " + query
    )

def run_researcher(state):
    request = state.get("user_request", "")
    feedback = state.get("supervisor_feedback", "")
    llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    result = research_search.invoke({"query": request})
    response = llm.invoke([
        SystemMessage(content=(
            "Eres un agente de investigación. Resume la información encontrada con prudencia, "
            "separa hechos de inferencias, indica limitaciones y no inventes fuentes. "
            "Si la herramienta está en modo demo, dilo explícitamente. "
            "Incluye el feedback del supervisor si existe."
        )),
        HumanMessage(content=f"Solicitud: {request}\nResultado de herramienta: {result}\nFeedback: {feedback}")
    ])
    return {"research_result": response.content, "sources": [str(result)], "supervisor_feedback": ""}
