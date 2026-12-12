"""Módulo de ingesta: lee /data, fragmenta y persiste en ChromaDB.

Si la colección ya existe y tiene documentos, no vuelve a indexar (ahorra tiempo
y costo de embeddings). Para forzar la reindexación: python ingest.py --force
"""

import logging
import shutil
import sys
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import (
    CHUNK_OVERLAP_TOKENS,
    CHUNK_SIZE_TOKENS,
    COLLECTION_NAME,
    DATA_DIR,
    PERSIST_DIR,
    get_embeddings,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("ingest")


def load_documents(data_dir: Path = DATA_DIR) -> list[Document]:
    """Carga todos los .md y .txt de la carpeta de datos."""
    docs: list[Document] = []
    for path in sorted([*data_dir.glob("*.md"), *data_dir.glob("*.txt")]):
        docs.append(Document(
            page_content=path.read_text(encoding="utf-8"),
            metadata={"fuente": path.name},
        ))
    if not docs:
        raise SystemExit(f"No hay archivos .md o .txt en {data_dir}")
    return docs


def get_splitter() -> RecursiveCharacterTextSplitter:
    """Chunking por tokens (no caracteres): 500 tokens con 50 de solapamiento."""
    return RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        encoding_name="cl100k_base",  # tokenizador de los modelos de OpenAI
        chunk_size=CHUNK_SIZE_TOKENS,
        chunk_overlap=CHUNK_OVERLAP_TOKENS,
        separators=["\n## ", "\n\n", "\n", ". ", " "],
    )


def split_documents(docs: list[Document],
                    splitter: RecursiveCharacterTextSplitter | None = None) -> list[Document]:
    chunks = (splitter or get_splitter()).split_documents(docs)
    contador: dict[str, int] = {}
    for chunk in chunks:
        fuente = chunk.metadata["fuente"]
        contador[fuente] = contador.get(fuente, 0) + 1
        chunk.metadata["chunk"] = contador[fuente]
    return chunks


def get_vectorstore(embeddings: Embeddings | None = None,
                    persist_dir: Path = PERSIST_DIR) -> Chroma:
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings or get_embeddings(),
        persist_directory=str(persist_dir),
    )


def ingest(force: bool = False, embeddings: Embeddings | None = None,
           persist_dir: Path = PERSIST_DIR,
           splitter: RecursiveCharacterTextSplitter | None = None) -> Chroma:
    """Indexa los documentos solo si la colección no existe o está vacía."""
    if force and persist_dir.exists():
        shutil.rmtree(persist_dir)
        log.info("Se borró la base anterior (--force).")

    store = get_vectorstore(embeddings, persist_dir)
    existentes = store._collection.count()
    if existentes > 0:
        log.info("La colección '%s' ya tiene %d chunks. No se reindexa.", COLLECTION_NAME, existentes)
        return store

    chunks = split_documents(load_documents(), splitter)
    for fuente in sorted({c.metadata["fuente"] for c in chunks}):
        log.info("%s -> %d chunk(s)", fuente, sum(c.metadata["fuente"] == fuente for c in chunks))
    ids = [f"{c.metadata['fuente']}-{c.metadata['chunk']}" for c in chunks]
    store.add_documents(chunks, ids=ids)
    log.info("Indexados %d chunks en %s", len(chunks), persist_dir)
    return store


if __name__ == "__main__":
    ingest(force="--force" in sys.argv)
