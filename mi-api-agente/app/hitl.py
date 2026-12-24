"""Human-in-the-loop: aprobación humana antes de una acción con efectos secundarios.

Después de la síntesis, si la tarea es "crítica" el grafo no ejecuta la acción
directamente: pasa por `human_approval`, que llama a `interrupt()`. LangGraph
guarda el estado en Redis y la ejecución queda en pausa hasta que alguien llama
a POST /tasks/{id}/approve, que la retoma con Command(resume=...).

Criterio de tarea crítica (determinista, no lo decide el LLM):
- el pedido incluye una acción con efectos fuera del sistema (publicar, enviar,
  compartir, notificar, borrar...), o
- HITL_SIEMPRE=true, para forzar la pausa en demos y pruebas.
"""

import os
import re
from collections.abc import Awaitable, Callable
from typing import Any, Literal

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END
from langgraph.types import interrupt

from app.state import OrchestratorState

# Acción con efectos secundarios: recibe (job_id, reporte) y devuelve un id de publicación
Publisher = Callable[[str, str], Awaitable[str]]

ACCIONES_CRITICAS = re.compile(
    r"\b(public\w*|envi\w*|compart\w*|notific\w*|mand\w*|borr\w*|elimin\w*)\b", re.IGNORECASE
)


def es_tarea_critica(pedido: str) -> tuple[bool, str]:
    if os.getenv("HITL_SIEMPRE", "false").lower() == "true":
        return True, "HITL_SIEMPRE=true: todas las tareas requieren aprobación."
    if match := ACCIONES_CRITICAS.search(pedido):
        return True, f"El pedido incluye una acción con efectos secundarios: '{match.group(0)}'."
    return False, ""


def _pedido(state: OrchestratorState) -> str:
    return next(m.content for m in state["messages"] if isinstance(m, HumanMessage))


def route_after_synthesis(state: OrchestratorState) -> Literal["human_approval", "__end__"]:
    critica, _ = es_tarea_critica(_pedido(state))
    return "human_approval" if critica else END


def build_hitl_nodes(publisher: Publisher):
    async def human_approval(state: OrchestratorState) -> dict[str, Any]:
        """Pausa obligatoria: el grafo se detiene acá hasta recibir la decisión humana."""
        _, motivo = es_tarea_critica(_pedido(state))
        borrador = state["messages"][-1].content
        # interrupt() detiene la ejecución y expone este payload al cliente.
        # Cuando se retoma, devuelve lo que llegue en Command(resume=...).
        decision = interrupt({
            "accion": "publicar_reporte",
            "motivo": motivo,
            "borrador": borrador,
            "pregunta": "¿Aprobás publicar este reporte?",
        })
        if not isinstance(decision, dict):
            decision = {"aprobado": bool(decision)}
        texto = "Aprobado por un humano." if decision.get("aprobado") else "Rechazado por un humano: no se publica."
        if decision.get("comentario"):
            texto += f" Comentario: {decision['comentario']}"
        return {
            "requiere_aprobacion": True,
            "motivo_aprobacion": motivo,
            "aprobacion": decision,
            "messages": [AIMessage(texto, name="human_approval")],
        }

    async def publish(state: OrchestratorState, config: RunnableConfig) -> dict[str, Any]:
        """La acción con efectos secundarios: solo se llega acá con aprobación."""
        job_id = config["configurable"]["thread_id"]
        reporte = next(
            m.content for m in reversed(state["messages"]) if getattr(m, "name", None) == "synthesizer"
        )
        publicacion_id = await publisher(job_id, reporte)
        return {
            "publicado": True,
            "messages": [AIMessage(f"Reporte publicado ({publicacion_id}).", name="publish")],
        }

    return human_approval, publish
