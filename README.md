# Sistema RAG escalable con Pinecone y búsqueda híbrida

Pre-entrega 4 · AI Engineering

Módulo de recuperación que indexa documentación técnica de Python en **Pinecone Serverless** y la consulta con un **recuperador híbrido** (búsqueda vectorial + BM25). Incluye un script de **evaluación** con Precision@5 y Recall@5 sobre un Golden Set.

## Estructura

```
├── setup_index.py        # Crea el índice Serverless si no existe (y valida la dimensión)
├── ingest.py             # Carga, chunking, embeddings y upsert a Pinecone
├── evaluate.py           # Precision@5 y Recall@5: BM25 vs. vectorial vs. híbrido
├── rag/
│   ├── config.py         # Variables de entorno y parámetros
│   └── system.py         # Clase RAGSystem (EnsembleRetriever)
└── data/
    ├── docs/             # Dataset: 6 documentos Markdown sobre Python
    └── golden_set.json   # 5 preguntas con su documento esperado
```

## Flujo

```
data/docs/*.md ──► RecursiveCharacterTextSplitter ──► OpenAI embeddings (1536) ──► Pinecone (namespace docs-python)
                                 │
                                 └──► data/chunks.jsonl ──► BM25

consulta ──► RAGSystem ──► EnsembleRetriever ─┬─► BM25 (léxico)        ─┐
                                              └─► Pinecone (semántico) ─┴─► fusión RRF ──► top-5
```

## Decisiones de diseño

- **Metadata completa:** cada vector guarda el texto original (`text`), `doc_id`, `fuente`, `pagina` (número de fragmento dentro del documento) y `categoria`. Así no hace falta una base relacional aparte para recuperar el contenido, y se puede filtrar por categoría.
- **Namespace:** los vectores van al namespace `docs-python`, para no mezclarlos con otros datos del mismo índice.
- **Dimensiones:** el índice se crea con 1536 dimensiones, las de `text-embedding-3-small`. `setup_index.py` corta con un error claro si encuentra un índice existente con otra dimensión.
- **IDs estables** (`asyncio-1`, `asyncio-2`, ...): volver a correr la ingesta actualiza los vectores en vez de duplicarlos.
- **Chunking:** `RecursiveCharacterTextSplitter` que corta primero por secciones (`## `). Como los documentos del dataset son cortos, se usan chunks de ~800 caracteres (≈ 200 tokens, una sección cada uno). Con documentación extensa conviene subir a 2.000-3.000 caracteres (≈ 500-800 tokens).
- **Híbrido:** `EnsembleRetriever` combina BM25 y Pinecone con pesos 0,5/0,5 y Reciprocal Rank Fusion. BM25 rescata términos exactos como `SecretStr`, `INFO` o `Semaphore`, que el embedding puede diluir; la búsqueda vectorial encuentra paráfrasis sin palabras en común.

## Cómo replicar el índice

Requiere Python 3.12+, una cuenta de [Pinecone](https://app.pinecone.io) (el plan gratuito alcanza) y una API key de OpenAI.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # completá PINECONE_API_KEY, OPENAI_API_KEY e INDEX_NAME

python setup_index.py              # 1. crea el índice Serverless (aws / us-east-1, dim 1536, coseno)
python ingest.py                   # 2. chunking + embeddings + upsert
python evaluate.py                 # 3. métricas en consola
```

Para probar una consulta suelta:

```bash
python -m rag.system "¿Cómo oculto una API key en los logs?"
```

## Evaluación

`data/golden_set.json` tiene 5 preguntas, cada una con el documento que debería recuperarse. Por cada pregunta se toman los 5 chunks recuperados y se calcula:

- **Recall@5:** 1 si al menos un chunk del documento esperado está en el top-5; si no, 0.
- **Precision@5:** cuántos de los 5 chunks pertenecen al documento esperado, dividido 5. Como cada documento tiene 2 o 3 chunks, el máximo posible por pregunta es 0,40-0,60, no 1.

El script compara las tres estrategias (solo BM25, solo vectorial e híbrida) e imprime el detalle por pregunta.

### Resultados

<!-- Reemplazar con la salida real de `python evaluate.py` -->

| Estrategia | Recall@5 | Precision@5 |
|---|---|---|
| BM25 | – | – |
| Vectorial | – | – |
| Híbrido | – | – |

**Lectura:** (completar según los resultados. Por ejemplo, si BM25 acierta en las preguntas con términos técnicos exactos y la vectorial en las parafraseadas, el híbrido debería igualar o superar a ambos.)
