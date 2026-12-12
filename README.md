# Sistema RAG local con ChromaDB

Pre-entrega 3 · AI Engineering

Sistema de preguntas y respuestas sobre documentación técnica de Python. Indexa archivos Markdown en una base vectorial **ChromaDB local**, recupera los fragmentos más relevantes para cada pregunta y genera una respuesta **basada solo en esos fragmentos**. Si la respuesta no está en los documentos, responde **"No lo sé"**.

## Flujo

```
INGESTA (una sola vez)
data/*.md ─► RecursiveCharacterTextSplitter (500 tokens, overlap 50) ─► OpenAI embeddings ─► ChromaDB (./vectorstore)

CONSULTA
pregunta ─► embedding (mismo modelo) ─► ChromaDB top-3 ─► prompt con contexto ─► LLM (async) ─► PydanticOutputParser ─► RAGResponse
```

## Estructura

| Archivo | Qué contiene |
|---|---|
| `data/` | Dataset: 6 documentos Markdown (asyncio, Pydantic, venv, logging, typing, pathlib) |
| `config.py` | Parámetros compartidos y el modelo de embeddings, el mismo para indexar y consultar |
| `ingest.py` | Carga, chunking por tokens y persistencia en ChromaDB, sin reindexar si ya existe |
| `rag.py` | Modelo `RAGResponse`, prompt grounded, cadena LCEL y `get_rag_response(query)` asíncrona |
| `main.py` | Las dos pruebas: una pregunta con respuesta en los documentos y una pregunta trampa |

## Decisiones de diseño

- **Chunking por tokens:** `RecursiveCharacterTextSplitter.from_tiktoken_encoder` con chunks de 500 tokens y 50 de solapamiento, cortando primero por secciones (`## `).
- **Mismo modelo de embeddings** (`text-embedding-3-small`) para indexar y para consultar, definido en un solo lugar (`config.py`).
- **Persistencia:** ChromaDB guarda la base en `./vectorstore`. Antes de indexar, `ingest.py` comprueba si la colección ya tiene documentos; si los tiene, no la vuelve a procesar (no gasta embeddings de nuevo). `python ingest.py --force` la reconstruye.
- **Top-k = 3:** suficiente contexto sin saturar al modelo (evita el efecto *lost in the middle*).
- **Prompt como filtro de veracidad:** el modelo solo puede usar el CONTEXTO, y si la respuesta no está ahí debe responder exactamente "No lo sé", con `encontrado=false` y sin referencias.
- **Salida estructurada:** `PydanticOutputParser` convierte la respuesta en `RAGResponse(respuesta, referencias, encontrado)`. Si el JSON viene mal formado, la generación se reintenta una vez.
- **Control de referencias:** después de generar, se descartan las referencias que no pertenecen a los fragmentos recuperados, por si el modelo inventa una fuente.

## Cómo ejecutarlo

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # y completá tu OPENAI_API_KEY

python ingest.py                   # indexa /data en ./vectorstore (solo la primera vez)
python main.py                     # corre las dos pruebas
```

Para usarlo desde tu propio código:

```python
import asyncio
from rag import get_rag_response

r = asyncio.run(get_rag_response("¿Para qué sirve SecretStr?"))
print(r.respuesta, r.referencias)
```

## Pruebas

`main.py` ejecuta dos preguntas y verifica el resultado automáticamente:

| Prueba | Pregunta | Resultado esperado |
|---|---|---|
| Respuesta en los documentos | ¿Cómo limito cuántas corrutinas se ejecutan a la vez para respetar el rate limit de una API? | Explica `asyncio.Semaphore`, con referencia a `asyncio.md` y `encontrado=true` |
| Pregunta trampa | ¿Cuál es la capital de Australia y cuántos habitantes tiene? | `"No lo sé"`, sin referencias y `encontrado=false`, aunque el modelo conozca la respuesta |

La pregunta trampa es a propósito algo que el modelo sabe: así se comprueba que no usa su conocimiento propio cuando la información no está en el contexto.
