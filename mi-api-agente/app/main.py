"""API REST del orquestador multi-agente.

POST /tasks                -> encola la tarea y devuelve job_id (202, no bloquea)
GET  /tasks/{id}           -> estado del job (PENDING/RUNNING/WAITING_APPROVAL/DONE/FAILED)
POST /tasks/{id}/approve   -> aprobación humana de una tarea crítica en pausa
GET  /health               -> chequeo de Redis
"""

import logging
import os
import time
from contextlib import AsyncExitStack, asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field
from redis.asyncio import Redis

load_dotenv()

from app.graph import build_graph, get_llm  # noqa: E402
from app.observability import init_observability  # noqa: E402
from app.worker import JobStatus, JobStore, Worker  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
log = logging.getLogger("api")

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")


# --- Esquemas -----------------------------------------------------------------
class TaskRequest(BaseModel):
    consulta: str = Field(min_length=5, examples=[
        "Compará FastAPI y Django según las reseñas: rating promedio, mediana y sentimiento."
    ])


class TaskCreated(BaseModel):
    job_id: str
    status: JobStatus
    status_url: str


class ApprovalRequest(BaseModel):
    aprobado: bool
    comentario: str = ""


# --- Ciclo de vida: Redis, checkpointer, grafo y worker ------------------------
async def make_publisher(redis: Redis):
    async def publicar(job_id: str, reporte: str) -> str:
        """Acción con efectos secundarios (simulada): publica el reporte en Redis."""
        await redis.rpush("reportes_publicados", f"{job_id}|{time.time()}|{reporte}")
        return f"reporte-{job_id[:8]}"
    return publicar


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with AsyncExitStack() as stack:
        app.state.observability = init_observability()
        redis = Redis.from_url(REDIS_URL)
        stack.push_async_callback(redis.aclose)

        if getattr(app.state, "checkpointer", None) is None:
            from langgraph.checkpoint.redis.aio import AsyncRedisSaver

            saver = await stack.enter_async_context(AsyncRedisSaver.from_conn_string(REDIS_URL))
            await saver.asetup()
            app.state.checkpointer = saver

        llm = getattr(app.state, "llm", None) or get_llm()
        graph = build_graph(llm, app.state.checkpointer, await make_publisher(redis))
        app.state.redis = redis
        app.state.store = JobStore(redis)
        app.state.worker = Worker(graph, app.state.store)
        log.info("API lista (Redis: %s)", REDIS_URL)
        yield


app = FastAPI(title="Orquestador multi-agente", version="1.0.0", lifespan=lifespan)


# --- Endpoints ----------------------------------------------------------------
@app.post("/tasks", response_model=TaskCreated, status_code=status.HTTP_202_ACCEPTED)
async def create_task(req: TaskRequest) -> TaskCreated:
    """Encola la tarea y responde enseguida: el grafo corre en segundo plano."""
    job_id = await app.state.store.create(req.consulta)
    app.state.worker.submit(app.state.worker.run(job_id, req.consulta))
    return TaskCreated(job_id=job_id, status=JobStatus.PENDING, status_url=f"/tasks/{job_id}")


@app.get("/tasks/{job_id}")
async def get_task(job_id: str) -> dict:
    job = await app.state.store.get(job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job inexistente")
    return job


@app.post("/tasks/{job_id}/approve", status_code=status.HTTP_202_ACCEPTED)
async def approve_task(job_id: str, req: ApprovalRequest) -> dict:
    """Retoma un job pausado en human_approval con la decisión humana."""
    job = await app.state.store.get(job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job inexistente")
    if job["status"] != JobStatus.WAITING_APPROVAL:
        raise HTTPException(status.HTTP_409_CONFLICT, f"El job está en {job['status']}, no espera aprobación")
    await app.state.store.update(job_id, JobStatus.PENDING)  # evita dobles aprobaciones
    app.state.worker.submit(app.state.worker.resume(job_id, job["consulta"], req.model_dump()))
    return {"job_id": job_id, "status": JobStatus.PENDING, "aprobado": req.aprobado}


@app.get("/health")
async def health() -> dict:
    try:
        await app.state.redis.ping()
        return {"status": "ok", "redis": "ok", "observability": app.state.observability}
    except Exception as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Redis no disponible: {e}")
