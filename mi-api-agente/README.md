# API de producción para el orquestador multi-agente

Pre-entrega 7 · AI Engineering

API REST con **FastAPI** que expone el orquestador multi-agente del Módulo 6 (supervisor + investigador + analista + síntesis). Encola cada tarea y responde enseguida con un `job_id`. Guarda el estado de los jobs y los checkpoints de LangGraph en **Redis**, envía trazas de cada ejecución a **Arize Phoenix** (o LangSmith) y **pausa para aprobación humana** las tareas críticas.

## Arquitectura

```
cliente ──POST /tasks──► FastAPI ──► Redis: job:{id} = PENDING ──► responde 202 + job_id (sin esperar)
                            │
                            └─► worker (asyncio task) ──► grafo LangGraph ──► checkpoints en Redis
                                       │                        │
                                       │                        └─► trazas ──► Phoenix / LangSmith
                                       ▼
                         RUNNING ─► DONE | FAILED | WAITING_APPROVAL ──POST /approve──► RUNNING ─► DONE

cliente ──GET /tasks/{id}──► lee el estado en Redis
```

### Grafo

```mermaid
graph TD;
    START([start]) --> supervisor
    supervisor -.-> research_agent
    supervisor -.-> analyst_agent
    supervisor -.-> synthesizer
    research_agent --> supervisor
    analyst_agent --> supervisor
    synthesizer -.->|tarea normal| END([end])
    synthesizer -.->|tarea crítica| human_approval
    human_approval -.->|aprobada| publish
    human_approval -.->|rechazada| END
    publish --> END
```

## Estructura

```
mi-api-agente/
├── app/
│   ├── main.py            # FastAPI: POST /tasks, GET /tasks/{id}, POST /tasks/{id}/approve, GET /health
│   ├── graph.py           # orquestador del Módulo 6 + checkpointer AsyncRedisSaver + nodos HITL
│   ├── worker.py          # ejecución en segundo plano y estados del job en Redis
│   ├── observability.py   # Arize Phoenix (OpenInference) o LangSmith
│   ├── hitl.py            # criterio de tarea crítica, nodo human_approval (interrupt) y publish
│   ├── state.py           # estado compartido del grafo
│   └── agents/            # investigador, analista y base de reseñas (del Módulo 6)
├── load_test.py           # 5 peticiones concurrentes + latencia p95
├── docker-compose.yml     # redis-stack + phoenix + api
├── Dockerfile
├── requirements.txt
├── .env.example
└── screenshots/           # capturas del dashboard
```

## Cómo cumple cada criterio

**API asíncrona (no bloquea).** `POST /tasks` solo crea el job en Redis y lanza la ejecución con `asyncio.create_task`; responde `202` en milisegundos. Todo es async nativo: Redis (`redis.asyncio`), el checkpointer (`AsyncRedisSaver`) y el LLM (`ainvoke`). No hay llamadas síncronas dentro de los endpoints.

**Estado en Redis.** Cada job es un hash `job:{id}` con estado, consulta, resultado, error y tiempos: `PENDING → RUNNING → DONE`, o `WAITING_APPROVAL` si espera aprobación. Si el grafo lanza cualquier excepción, el worker la captura y deja el job en `FAILED` con el error, así el cliente nunca queda haciendo polling para siempre. Los checkpoints del grafo van al mismo Redis con `AsyncRedisSaver`, usando el `job_id` como `thread_id`.

**Observabilidad.** `observability.py` registra Phoenix con OpenTelemetry e instrumenta LangChain con OpenInference. Cada ejecución genera una traza con todos los nodos del grafo, las llamadas a herramientas y las llamadas al LLM, con sus tokens. Las trazas llevan el `job_id` en la metadata para filtrarlas. Con `OBSERVABILITY_PROVIDER=langsmith` se usa LangSmith en su lugar.

**Human-in-the-loop.** Después de la síntesis, si la tarea es crítica el grafo entra en `human_approval`, que llama a `interrupt()`. LangGraph guarda el estado en Redis y la ejecución queda pausada (el job pasa a `WAITING_APPROVAL` y expone el borrador y el motivo). `POST /tasks/{id}/approve` la retoma con `Command(resume=...)`: si se aprueba, el nodo `publish` ejecuta la acción con efectos secundarios (publicar el reporte, simulado en la lista `reportes_publicados` de Redis); si se rechaza, termina sin publicar. Una tarea es crítica cuando el pedido incluye una acción con efectos fuera del sistema (publicar, enviar, compartir, notificar, borrar). El criterio lo aplica el código, no el LLM. `HITL_SIEMPRE=true` fuerza la pausa en todas las tareas.

Como el estado está en Redis, un job pausado sobrevive a un reinicio de la API.

## Cómo levantarlo

### Opción A: Docker Compose (recomendada)

```bash
cp .env.example .env          # completá OPENAI_API_KEY
docker compose up --build
```

- API: http://localhost:8000 (documentación interactiva en http://localhost:8000/docs)
- Phoenix: http://localhost:6006

### Opción B: local

Redis tiene que ser **Redis Stack**, porque el checkpointer de LangGraph usa los módulos RedisJSON y RediSearch.

```bash
docker run -d --name redis -p 6379:6379 redis/redis-stack-server:latest
docker run -d --name phoenix -p 6006:6006 arizephoenix/phoenix:latest

python3.12 -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env          # completá OPENAI_API_KEY
uvicorn app.main:app --reload
```

## Cómo probarlo

```bash
# 1. Tarea normal
curl -X POST localhost:8000/tasks -H "Content-Type: application/json" \
     -d '{"consulta": "Compará FastAPI y Django según las reseñas: rating promedio, mediana y sentimiento."}'
# -> {"job_id": "...", "status": "PENDING", "status_url": "/tasks/..."}

curl localhost:8000/tasks/<job_id>          # PENDING -> RUNNING -> DONE

# 2. Tarea crítica (pasa por aprobación humana)
curl -X POST localhost:8000/tasks -H "Content-Type: application/json" \
     -d '{"consulta": "Compará FastAPI y Django y publicá el reporte."}'
curl localhost:8000/tasks/<job_id>          # WAITING_APPROVAL, con el borrador y el motivo
curl -X POST localhost:8000/tasks/<job_id>/approve -H "Content-Type: application/json" \
     -d '{"aprobado": true, "comentario": "Revisado"}'
curl localhost:8000/tasks/<job_id>          # DONE, publicado: true
```

### Las 5 peticiones concurrentes

```bash
python load_test.py                        # 5 tareas normales
python load_test.py --criticas --aprobar   # 5 tareas críticas, aprobadas automáticamente
```

El script lanza las 5 a la vez, espera a que terminen e imprime la latencia de cada una, la p95 medida desde el cliente y cuánto tardó cada `POST /tasks` en responder.

Después, en Phoenix (http://localhost:6006, proyecto `mi-api-agente`):
1. **Trazas:** abrí la lista y una traza completa para ver el árbol de nodos.
2. **Costo por ejecución:** Phoenix lo calcula con los tokens de entrada y salida de cada llamada. Si aparece vacío, revisá que el modelo tenga precio cargado en la configuración de modelos de Phoenix.
3. **Latencia p95:** en las métricas del proyecto.

Guardá las capturas en `screenshots/` (ahí hay una guía de cuáles sacar).

## Resultados de la prueba de carga

<!-- Completar con la salida de load_test.py y lo que se ve en el dashboard -->

| Métrica | Valor |
|---|---|
| Costo promedio por ejecución | – |
| Latencia p95 (dashboard) | – |
| Latencia p95 (cliente) | – |
| Tiempo máximo de respuesta de `POST /tasks` | – |

**Lectura del dashboard:** (completar: qué nodo concentra la latencia y cuál consume más tokens. Lo esperable es que los especialistas, que hacen varias llamadas al LLM con herramientas, y el sintetizador, que recibe todos los aportes, sean los más costosos.)
