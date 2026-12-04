"""Definición del agente ReAct con LangGraph.

    START -> agente --(tools_condition)--> herramientas -> agente -> ... -> END

El modelo decide solo si llama a una herramienta (no hay if/else manuales):
si su respuesta trae tool_calls, tools_condition manda al nodo de
herramientas; si no, termina. Después de cada herramienta se vuelve al
modelo, que razona con el resultado: ese es el ciclo.
"""

import os
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import SystemMessage, trim_messages
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from tools import TOOLS

SYSTEM_PROMPT = """Sos un asistente de atención al cliente con acceso a la base de pedidos.

Reglas:
- Usá las herramientas para obtener datos; nunca inventes números.
- Si una herramienta devuelve un "error" o datos incompletos, intentá de nuevo
  con otra herramienta o con otros parámetros (por ejemplo, buscar el ID del
  cliente por nombre). Si aun así no alcanza, pedile una aclaración al usuario.
- Si hay más de un cliente que coincide, preguntá cuál es antes de seguir.
- Usá el contexto de la conversación: si el usuario dice "¿y el último?",
  se refiere al cliente del que venían hablando.
- Respondé en español, breve, con montos en formato $14.500."""

# Límite de mensajes enviados al modelo, para que el estado acumulado no crezca
# sin techo ("estado sucio"). El historial completo sigue guardado en SQLite.
MAX_MENSAJES_CONTEXTO = 20


class AgentState(MessagesState):
    """Estado del grafo. Hereda `messages` de MessagesState, cuyo reducer
    (add_messages) agrega los mensajes nuevos en lugar de reemplazarlos."""


def get_llm() -> BaseChatModel:
    """Crea el LLM según LLM_PROVIDER (openai | anthropic)."""
    provider = os.getenv("LLM_PROVIDER", "openai").lower()
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"), temperature=0
        )
    raise ValueError(f"LLM_PROVIDER no soportado: {provider!r}")


def build_graph(llm: BaseChatModel, checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    """Arma y compila el grafo con el checkpointer dado."""
    llm_con_tools = llm.bind_tools(TOOLS)

    async def agente(state: AgentState) -> dict[str, Any]:
        """Nodo del modelo: razona y decide si llama a una herramienta."""
        historial = trim_messages(
            state["messages"],
            strategy="last",
            token_counter=len,  # cuenta mensajes, no tokens
            max_tokens=MAX_MENSAJES_CONTEXTO,
            start_on="human",
            include_system=False,
        )
        respuesta = await llm_con_tools.ainvoke([SystemMessage(SYSTEM_PROMPT), *historial])
        return {"messages": [respuesta]}

    builder = StateGraph(AgentState)
    builder.add_node("agente", agente)
    # handle_tool_errors=True: si una herramienta lanza una excepción, el error
    # vuelve al modelo como mensaje en vez de romper el grafo (ciclo de retorno).
    builder.add_node("tools", ToolNode(TOOLS, handle_tool_errors=True))

    builder.add_edge(START, "agente")
    builder.add_conditional_edges("agente", tools_condition)  # -> "tools" o END
    builder.add_edge("tools", "agente")

    return builder.compile(checkpointer=checkpointer)
