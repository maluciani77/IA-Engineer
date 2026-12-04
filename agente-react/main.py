"""Prueba del agente: razonamiento multi-paso + memoria por thread_id.

Ejecuta una conversación de 2 turnos con el mismo thread_id, muestra la traza
ReAct en consola y la guarda en traces/traza.json.
"""

import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from graph import build_graph, get_llm

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("agente")

DB_PATH = "checkpoints.sqlite"
RECURSION_LIMIT = 10  # techo de pasos por invocación: evita bucles infinitos
THREAD_ID = "sesion-demo-1"

PREGUNTAS = [
    "¿Cuántos pedidos tuvo Ana Gómez y cuál fue el total?",
    "¿Y el último? ¿Qué tenía y ya llegó?",
]


def describir(msg: BaseMessage) -> dict[str, Any]:
    """Convierte un mensaje en un paso legible de la traza."""
    if isinstance(msg, AIMessage) and msg.tool_calls:
        return {
            "tipo": "decision",
            "tool_calls": [{"herramienta": tc["name"], "args": tc["args"]} for tc in msg.tool_calls],
        }
    if isinstance(msg, ToolMessage):
        return {"tipo": "observacion", "herramienta": msg.name, "resultado": msg.content}
    return {"tipo": "respuesta", "contenido": msg.content}


async def run(llm: BaseChatModel, trace_path: Path, nota: str | None = None) -> list[dict[str, Any]]:
    turnos: list[dict[str, Any]] = []
    async with AsyncSqliteSaver.from_conn_string(DB_PATH) as checkpointer:
        graph = build_graph(llm, checkpointer)
        config = {"configurable": {"thread_id": THREAD_ID}, "recursion_limit": RECURSION_LIMIT}

        for pregunta in PREGUNTAS:
            log.info("Usuario: %s", pregunta)
            pasos: list[dict[str, Any]] = []
            async for update in graph.astream(
                {"messages": [HumanMessage(pregunta)]}, config, stream_mode="updates"
            ):
                for nodo, datos in update.items():
                    for msg in datos["messages"]:
                        paso = {"nodo": nodo, **describir(msg)}
                        pasos.append(paso)
                        if paso["tipo"] == "decision":
                            for tc in paso["tool_calls"]:
                                log.info("→ Decide usar: %s(%s)", tc["herramienta"], tc["args"])
                        elif paso["tipo"] == "observacion":
                            log.info("→ %s devuelve: %s", paso["herramienta"], paso["resultado"])
                        else:
                            log.info("Respuesta: %s", paso["contenido"])
            llamadas = sum(len(p["tool_calls"]) for p in pasos if p["tipo"] == "decision")
            turnos.append({"usuario": pregunta, "llamadas_a_herramientas": llamadas, "pasos": pasos})

        estado = await graph.aget_state(config)
        total_mensajes = len(estado.values["messages"])

    traza = {
        "generada": datetime.now().isoformat(timespec="seconds"),
        "thread_id": THREAD_ID,
        "recursion_limit": RECURSION_LIMIT,
        "mensajes_guardados_en_sqlite": total_mensajes,
        **({"nota": nota} if nota else {}),
        "turnos": turnos,
    }
    trace_path.parent.mkdir(exist_ok=True)
    trace_path.write_text(json.dumps(traza, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Traza guardada en %s", trace_path)
    return turnos


if __name__ == "__main__":
    asyncio.run(run(get_llm(), Path("traces/traza.json")))
