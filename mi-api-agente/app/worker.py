"""Worker: ejecuta el grafo en segundo plano y guarda el estado del job en Redis.

Estados: PENDING -> RUNNING -> DONE
                            -> WAITING_APPROVAL -> RUNNING -> DONE
                            -> FAILED (ante cualquier excepción)

Cada job usa su job_id como thread_id de LangGraph, así el checkpoint en Redis
y el estado del job quedan vinculados.
"""

import asyncio
import json
import logging
import time
import uuid
from enum import StrEnum
from typing import Any

from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command
from redis.asyncio import Redis

from app.observability import trace_config

log = logging.getLogger("worker")

RECURSION_LIMIT = 25
JOB_TTL_SECONDS = 7 * 24 * 3600


class JobStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    DONE = "DONE"
    FAILED = "FAILED"


class JobStore:
    """Estado de los jobs en Redis: un hash por job (job:{id})."""

    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    @staticmethod
    def key(job_id: str) -> str:
        return f"job:{job_id}"

    async def create(self, consulta: str) -> str:
        job_id = uuid.uuid4().hex
        ahora = str(time.time())
        await self.redis.hset(self.key(job_id), mapping={
            "job_id": job_id, "status": JobStatus.PENDING, "consulta": consulta,
            "created_at": ahora, "updated_at": ahora,
        })
        await self.redis.expire(self.key(job_id), JOB_TTL_SECONDS)
        return job_id

    async def update(self, job_id: str, status: JobStatus, **campos: Any) -> None:
        datos = {"status": status, "updated_at": str(time.time())}
        datos |= {k: v if isinstance(v, str) else json.dumps(v, ensure_ascii=False) for k, v in campos.items()}
        await self.redis.hset(self.key(job_id), mapping=datos)

    async def get(self, job_id: str) -> dict[str, Any] | None:
        datos = await self.redis.hgetall(self.key(job_id))
        if not datos:
            return None
        job: dict[str, Any] = {k.decode() if isinstance(k, bytes) else k: v.decode() if isinstance(v, bytes) else v
                               for k, v in datos.items()}
        for campo in ("resultado", "aprobacion_pendiente", "flujo"):
            if campo in job:
                job[campo] = json.loads(job[campo])
        job["duracion_s"] = round(float(job["updated_at"]) - float(job["created_at"]), 2)
        return job


class Worker:
    def __init__(self, graph: CompiledStateGraph, store: JobStore) -> None:
        self.graph = graph
        self.store = store
        self._tasks: set[asyncio.Task] = set()  # referencias fuertes: evita que el GC cancele tareas

    def submit(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def config(self, job_id: str, consulta: str) -> dict[str, Any]:
        return {
            "configurable": {"thread_id": job_id},
            "recursion_limit": RECURSION_LIMIT,
            **trace_config(job_id, consulta),
        }

    async def run(self, job_id: str, consulta: str) -> None:
        entrada = {"messages": [HumanMessage(consulta)], "contributions": [], "iteraciones": 0}
        await self._execute(job_id, consulta, entrada)

    async def resume(self, job_id: str, consulta: str, decision: dict[str, Any]) -> None:
        await self._execute(job_id, consulta, Command(resume=decision))

    async def _execute(self, job_id: str, consulta: str, entrada: Any) -> None:
        config = self.config(job_id, consulta)
        try:
            await self.store.update(job_id, JobStatus.RUNNING)
            await self.graph.ainvoke(entrada, config)
            snapshot = await self.graph.aget_state(config)
            flujo = [getattr(m, "name", None) or m.type for m in snapshot.values["messages"]]

            if snapshot.next:  # el grafo quedó pausado en un interrupt()
                pendiente = snapshot.tasks[0].interrupts[0].value
                await self.store.update(job_id, JobStatus.WAITING_APPROVAL,
                                        aprobacion_pendiente=pendiente, flujo=flujo)
                log.info("Job %s en pausa: esperando aprobación humana", job_id)
                return

            valores = snapshot.values
            sintesis = next((m.content for m in reversed(valores["messages"])
                             if getattr(m, "name", None) == "synthesizer"), "")
            await self.store.update(job_id, JobStatus.DONE, flujo=flujo, resultado={
                "respuesta": sintesis,
                "decisiones_supervisor": valores.get("iteraciones"),
                "task_completed": valores.get("task_completed"),
                "requiere_aprobacion": valores.get("requiere_aprobacion", False),
                "aprobacion": valores.get("aprobacion"),
                "publicado": valores.get("publicado", False),
            })
            log.info("Job %s terminado", job_id)
        except Exception as e:  # nunca dejar un job colgado en RUNNING
            log.exception("Job %s falló", job_id)
            await self.store.update(job_id, JobStatus.FAILED, error=f"{type(e).__name__}: {e}")
