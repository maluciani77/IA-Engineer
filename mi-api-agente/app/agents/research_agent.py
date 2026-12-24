"""Agente de investigación: consulta la fuente de datos (búsqueda simulada).

Solo tiene herramientas de lectura: no calcula ni opina.
"""

from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

from app.agents.data import FRAMEWORKS

PROMPT = """Sos un agente de investigación. Tu único trabajo es obtener datos
con tus herramientas y devolverlos completos y textuales.
- No hagas cálculos, promedios ni juicios de valor: eso lo hace otro agente.
- Si un framework no existe en la base, decilo explícitamente.
- Terminá con un bloque de datos claro: framework, ratings (lista) y textos de reseñas."""


@tool
def listar_frameworks() -> list[str]:
    """Lista los frameworks disponibles en la base de reseñas.
    Usala primero si no sabés qué nombres exactos acepta buscar_resenas."""
    return sorted(FRAMEWORKS)


@tool
def buscar_resenas(framework: str) -> dict[str, Any]:
    """Devuelve la ficha y todas las reseñas (rating 1-5 y texto) de un framework web
    de Python. Args: framework: nombre en minúsculas, por ejemplo "fastapi" o "django"."""
    datos = FRAMEWORKS.get(framework.strip().lower())
    if datos is None:
        return {"error": f"'{framework}' no está en la base. Disponibles: {sorted(FRAMEWORKS)}"}
    return datos


TOOLS = [listar_frameworks, buscar_resenas]


def build_research_agent(llm: BaseChatModel):
    return create_react_agent(llm, TOOLS, prompt=PROMPT, name="research_agent")

