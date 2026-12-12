"""Paso 2: carga los documentos, los divide en chunks y los sube a Pinecone.

Cada vector lleva en su metadata el texto original y datos para filtrar:
doc_id, fuente, página/fragmento y categoría. Así no hace falta una base
relacional aparte para recuperar el contenido.
"""

import json
import logging
import re
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.config import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    CHUNKS_PATH,
    DOCS_DIR,
    INDEX_NAME,
    NAMESPACE,
    get_embeddings,
    require_env,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("ingest")

FRONT_MATTER = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)


def load_markdown(path: Path) -> Document:
    """Lee un .md con front matter (doc_id, categoria) y lo convierte en Document."""
    raw = path.read_text(encoding="utf-8")
    meta: dict[str, str] = {}
    if match := FRONT_MATTER.match(raw):
        for linea in match.group(1).splitlines():
            clave, _, valor = linea.partition(":")
            meta[clave.strip()] = valor.strip()
        raw = raw[match.end():]
    return Document(
        page_content=raw.strip(),
        metadata={
            "doc_id": meta.get("doc_id", path.stem),
            "categoria": meta.get("categoria", "general"),
            "fuente": path.name,
        },
    )


def build_chunks(docs_dir: Path = DOCS_DIR) -> list[Document]:
    """Divide los documentos con RecursiveCharacterTextSplitter."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n## ", "\n\n", "\n", ". ", " "],  # corta primero por secciones
    )
    chunks: list[Document] = []
    for path in sorted(docs_dir.glob("*.md")):
        doc = load_markdown(path)
        partes = splitter.split_documents([doc])
        for i, chunk in enumerate(partes, start=1):
            chunk.metadata["pagina"] = i  # en Markdown: n.º de fragmento dentro del documento
            chunk.metadata["chunk_id"] = f"{chunk.metadata['doc_id']}-{i}"
        chunks.extend(partes)
        log.info("%s -> %d chunk(s)", path.name, len(partes))
    return chunks


def save_chunks(chunks: list[Document], path: Path = CHUNKS_PATH) -> None:
    """Guarda el corpus localmente: BM25 necesita el texto completo para indexar."""
    with path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps({"page_content": c.page_content, "metadata": c.metadata},
                               ensure_ascii=False) + "\n")


def upload(chunks: list[Document]) -> None:
    from langchain_pinecone import PineconeVectorStore

    store = PineconeVectorStore(
        index_name=INDEX_NAME,
        embedding=get_embeddings(),
        namespace=NAMESPACE,   # separa este corpus de otros datos del índice
        text_key="text",       # el texto original queda en metadata["text"]
    )
    ids = [c.metadata["chunk_id"] for c in chunks]  # IDs estables: re-ingestar no duplica
    store.add_documents(chunks, ids=ids)
    log.info("Subidos %d chunks a '%s' (namespace '%s').", len(chunks), INDEX_NAME, NAMESPACE)


if __name__ == "__main__":
    require_env("PINECONE_API_KEY", "OPENAI_API_KEY")
    chunks = build_chunks()
    save_chunks(chunks)
    log.info("Corpus local guardado en %s", CHUNKS_PATH)
    upload(chunks)
