"""Estado compartido del orquestador.

Hereda `messages` de MessagesState (historial visible de la conversación) y
agrega campos estructurados para que el supervisor sepa qué aportó cada agente
sin tener que releer todo el historial.
"""

import operator
from typing import Annotated, Literal, TypedDict

from langgraph.graph import MessagesState

AgentName = Literal["research_agent", "analyst_agent"]


class Contribution(TypedDict):
    """Un aporte de un especialista: quién, qué se le pidió y qué devolvió."""

    agente: AgentName
    instruccion: str
    resultado: str
    paso: int


class OrchestratorState(MessagesState):
    # Registro acumulativo de aportes (el reducer operator.add los suma, no los pisa)
    contributions: Annotated[list[Contribution], operator.add]
    # Decisión del supervisor
    next_agent: str
    instruccion_actual: str
    # Control de flujo
    iteraciones: int
    task_completed: bool
    motivo_cierre: str
    # Human-in-the-loop
    requiere_aprobacion: bool
    motivo_aprobacion: str
    aprobacion: dict
    publicado: bool
