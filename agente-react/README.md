# Agente ReAct con memoria persistente (LangGraph)

Pre-entrega 5 · AI Engineering

Agente de atención al cliente que responde preguntas sobre pedidos consultando una base de datos simulada. **Decide solo** qué herramienta usar y cuántas veces, **reintenta** cuando una herramienta devuelve error, y **recuerda la conversación** por `thread_id` gracias a un checkpointer SQLite.

## Arquitectura

```
          ┌──────────────────────────────┐
          ▼                              │
START ─► agente ──(tools_condition)──► tools
          │     sin tool_calls
          ▼
         END
```

| Archivo | Qué contiene |
|---|---|
| `tools.py` | 3 herramientas con `@tool` y docstrings descriptivos: `buscar_cliente`, `buscar_pedidos`, `detalle_pedido` |
| `graph.py` | `AgentState(MessagesState)`, nodo del modelo con `llm.bind_tools()`, `ToolNode` y arista condicional `tools_condition` |
| `main.py` | Prueba asíncrona de 2 turnos con el mismo `thread_id`, `recursion_limit=10` y traza en `traces/traza.json` |
| `traces/` | Trazas de ejecución del ciclo ReAct en JSON |

## Cómo cumple cada criterio

- **Autonomía:** no hay `if/else` de ruteo. El LLM recibe las herramientas con `bind_tools()` y `tools_condition` decide el camino según si la respuesta trae `tool_calls`.
- **Ciclo de retorno:** las herramientas devuelven `{"error": ...}` con una pista de cómo seguir, y `ToolNode(handle_tool_errors=True)` convierte cualquier excepción en un mensaje para el modelo. El prompt de sistema le indica reintentar con otra herramienta o pedir aclaración (por ejemplo, si hay dos clientes con el mismo nombre).
- **Resiliencia de estado:** `AsyncSqliteSaver` (la versión asíncrona de `SqliteSaver`) guarda cada paso en `checkpoints.sqlite`. Con el mismo `thread_id`, la pregunta "¿y el último?" se responde sabiendo de qué cliente se hablaba, incluso si se reinicia el programa.
- **Bucles infinitos:** `recursion_limit=10` en la configuración de cada invocación.
- **Estado sucio:** el historial completo queda en SQLite, pero al modelo se le envían solo los últimos 20 mensajes (`trim_messages`).
- **Código limpio:** Python 3.12, type hints en todo y ejecución con `asyncio` (`ainvoke`, `astream`).

## Cómo levantarlo

```bash
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # y completá tu API key
python main.py
```

## Traza esperada

```
Usuario: ¿Cuántos pedidos tuvo Ana Gómez y cuál fue el total?
→ Decide usar: buscar_cliente({'nombre': 'Ana Gómez'})
→ buscar_cliente devuelve: {"coincidencias": [{"cliente_id": 102, ...}]}
→ Decide usar: buscar_pedidos({'cliente_id': 102})
→ buscar_pedidos devuelve: {"pedidos": 3, "total": 14500, ...}
Respuesta: Ana Gómez tuvo 3 pedidos por un total de $14.500.

Usuario: ¿Y el último? ¿Qué tenía y ya llegó?          (mismo thread_id)
→ Decide usar: detalle_pedido({'pedido_id': 5047})
→ detalle_pedido devuelve: {"items": ["Mouse inalámbrico", "Auriculares"], "estado": "en camino"}
Respuesta: El último pedido es el 5047: mouse inalámbrico y auriculares. Está en camino.
```

El primer turno usa **dos herramientas en cadena** (razonamiento multi-paso): necesita el ID del cliente antes de buscar sus pedidos.

- `traces/traza.json`: traza real, generada al correr `python main.py` con el LLM.
- `traces/traza_ejemplo_simulada.json`: misma prueba con un modelo de respuestas guionadas (sin gastar API). Incluye un primer intento con un ID equivocado para mostrar el ciclo de retorno: la herramienta devuelve error y el agente se corrige.
