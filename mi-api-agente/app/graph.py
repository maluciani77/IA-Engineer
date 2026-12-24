"""Grafo del orquestador (Módulo 6) + checkpointer de Redis + Human-in-the-loop.

                ┌──────────► research_agent ──┐
    START ─► supervisor ◄──────────────────────┤
                ├──────────► analyst_agent ───┘
                └──────────► synthesizer ─┬─► END
                                          └─► human_approval ─┬─► publish ─► END
                                              (interrupt)     └─► END (rechazada)

El supervisor decide en cada vuelta quién interviene. Los especialistas
siempre devuelven el control al supervisor, que valida su trabajo con una
rúbrica antes de cerrar.
"""

import os
from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel, Field

from app.agents.analyst_agent import build_analyst_agent
from app.agents.research_agent import build_research_agent
from app.hitl import Publisher, build_hitl_nodes, route_after_synthesis
from app.state import Contribution, OrchestratorState

MAX_ITERACIONES = 6  # techo de decisiones del supervisor: evita el "supervisor infinito"

SUPERVISOR_PROMPT = """Sos el supervisor de un equipo de agentes. Dada la solicitud del
usuario y los aportes registrados, decidí quién debe intervenir ahora o si es momento
de finalizar.

Agentes disponibles:
- research_agent: obtiene datos de la base de reseñas (ficha, ratings y textos). No calcula.
- analyst_agent: calcula estadísticas y sentimiento sobre datos YA obtenidos. No busca.

Rúbrica de suficiencia (todas deben cumplirse para elegir FINISH):
1. Hay datos del research_agent para CADA elemento que pide el usuario.
2. Hay un análisis del analyst_agent con números calculados por herramientas para cada elemento.
3. El análisis usa los mismos datos que obtuvo la investigación (cantidad de reseñas coherente).
4. Ningún aporte contiene errores sin resolver.

Reglas:
- No envíes al analista antes de tener datos.
- Si un aporte no cumple la rúbrica, reenviá al MISMO agente con una instrucción concreta
  de qué corregir (máximo una corrección por agente).
- La instrucción debe ser autocontenida: el especialista no ve la conversación completa.
- Si un dato no existe en la fuente, no insistas: finalizá y la síntesis lo aclarará."""

SYNTH_PROMPT = """Sos el redactor final. Con la solicitud del usuario y los aportes de los
especialistas, escribí una respuesta clara en español:
- Respondé exactamente lo que se pidió, con los números del analista.
- Indicá qué agente aportó cada parte cuando ayude a la trazabilidad.
- Si algún dato faltó, decilo. No inventes información que no esté en los aportes."""


class SupervisorDecision(BaseModel):
    """Salida estructurada del supervisor."""

    siguiente: Literal["research_agent", "analyst_agent", "FINISH"] = Field(
        description="Quién interviene ahora, o FINISH si la rúbrica se cumple."
    )
    instruccion: str = Field(
        description="Tarea autocontenida para el especialista (vacía si es FINISH)."
    )
    razon: str = Field(description="Por qué se toma esta decisión, citando la rúbrica.")


def get_llm() -> BaseChatModel:
    provider = os.getenv("LLM_PROVIDER", "openai").lower()
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"), temperature=0)
    raise ValueError(f"LLM_PROVIDER no soportado: {provider!r}")


def pedido_original(state: OrchestratorState) -> str:
    """Primer mensaje humano: la solicitud del usuario."""
    return next(m.content for m in state["messages"] if isinstance(m, HumanMessage))


def resumen_aportes(contribs: list[Contribution]) -> str:
    if not contribs:
        return "(todavía no hay aportes)"
    return "\n\n".join(
        f"[Paso {c['paso']} · {c['agente']}]\nInstrucción: {c['instruccion']}\nResultado:\n{c['resultado']}"
        for c in contribs
    )


def build_graph(
    llm: BaseChatModel, checkpointer: BaseCheckpointSaver, publisher: Publisher
) -> CompiledStateGraph:
    research = build_research_agent(llm)
    analyst = build_analyst_agent(llm)
    supervisor_llm = llm.with_structured_output(SupervisorDecision)

    # --- Supervisor ---------------------------------------------------------
    async def supervisor(state: OrchestratorState) -> dict[str, Any]:
        iteraciones = state.get("iteraciones", 0) + 1
        if iteraciones > MAX_ITERACIONES:
            return {
                "next_agent": "FINISH",
                "iteraciones": iteraciones,
                "task_completed": False,
                "motivo_cierre": f"Se alcanzó el máximo de {MAX_ITERACIONES} decisiones.",
            }
        contexto = (
            f"Solicitud del usuario:\n{pedido_original(state)}\n\n"
            f"Aportes registrados:\n{resumen_aportes(state.get('contributions', []))}"
        )
        decision: SupervisorDecision = await supervisor_llm.ainvoke(
            [SystemMessage(SUPERVISOR_PROMPT), HumanMessage(contexto)]
        )
        update: dict[str, Any] = {
            "next_agent": decision.siguiente,
            "instruccion_actual": decision.instruccion,
            "iteraciones": iteraciones,
            "messages": [AIMessage(
                f"→ {decision.siguiente}: {decision.instruccion or 'cerrar'} (razón: {decision.razon})",
                name="supervisor",
            )],
        }
        if decision.siguiente == "FINISH":
            update |= {"task_completed": True, "motivo_cierre": decision.razon}
        return update

    def route(state: OrchestratorState) -> Literal["research_agent", "analyst_agent", "synthesizer"]:
        siguiente = state["next_agent"]
        return "synthesizer" if siguiente == "FINISH" else siguiente

    # --- Especialistas --------------------------------------------------------
    # Cada uno recibe SOLO su instrucción y el contexto mínimo necesario, no todo
    # el historial: evita la contaminación de contexto.
    def make_specialist(nombre: str, agente, necesita_datos: bool):
        async def nodo(state: OrchestratorState) -> dict[str, Any]:
            instruccion = state["instruccion_actual"]
            mensaje = instruccion
            if necesita_datos:
                datos = [c for c in state.get("contributions", []) if c["agente"] == "research_agent"]
                mensaje += "\n\nDatos obtenidos por la investigación:\n" + resumen_aportes(datos)
            salida = await agente.ainvoke({"messages": [HumanMessage(mensaje)]})
            resultado = salida["messages"][-1].content
            aporte: Contribution = {
                "agente": nombre,
                "instruccion": instruccion,
                "resultado": resultado,
                "paso": state["iteraciones"],
            }
            return {"contributions": [aporte], "messages": [AIMessage(resultado, name=nombre)]}

        return nodo

    # --- Síntesis final -------------------------------------------------------
    async def synthesizer(state: OrchestratorState) -> dict[str, Any]:
        nota = "" if state.get("task_completed") else (
            f"\n\nAtención: el flujo se cortó antes de cumplir la rúbrica ({state.get('motivo_cierre')})."
        )
        contexto = (
            f"Solicitud:\n{pedido_original(state)}\n\n"
            f"Aportes:\n{resumen_aportes(state.get('contributions', []))}{nota}"
        )
        respuesta = await llm.ainvoke([SystemMessage(SYNTH_PROMPT), HumanMessage(contexto)])
        return {"messages": [AIMessage(respuesta.content, name="synthesizer")]}

    builder = StateGraph(OrchestratorState)
    builder.add_node("supervisor", supervisor)
    builder.add_node("research_agent", make_specialist("research_agent", research, necesita_datos=False))
    builder.add_node("analyst_agent", make_specialist("analyst_agent", analyst, necesita_datos=True))
    builder.add_node("synthesizer", synthesizer)

    builder.add_edge(START, "supervisor")
    builder.add_conditional_edges("supervisor", route)
    builder.add_edge("research_agent", "supervisor")
    builder.add_edge("analyst_agent", "supervisor")
    # Human-in-the-loop: si la tarea es crítica, pausa antes de la acción con efectos
    human_approval, publish = build_hitl_nodes(publisher)
    builder.add_node("human_approval", human_approval)
    builder.add_node("publish", publish)
    builder.add_conditional_edges("synthesizer", route_after_synthesis)  # -> human_approval | END
    builder.add_conditional_edges(
        "human_approval",
        lambda s: "publish" if s["aprobacion"].get("aprobado") else END,
        ["publish", END],
    )
    builder.add_edge("publish", END)

    # El checkpointer (Redis) guarda el estado en cada paso: así el grafo puede
    # quedar pausado en human_approval y retomarse más tarde, incluso tras reiniciar la API.
    return builder.compile(checkpointer=checkpointer)
