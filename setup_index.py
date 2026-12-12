"""Paso 1: verifica que exista el índice Serverless de Pinecone y lo crea si hace falta."""

import logging
import time

from pinecone import Pinecone, ServerlessSpec

from rag.config import (
    EMBEDDING_DIM,
    INDEX_NAME,
    PINECONE_CLOUD,
    PINECONE_REGION,
    require_env,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("setup")


def ensure_index(pc: Pinecone) -> None:
    if pc.has_index(INDEX_NAME):
        dim = pc.describe_index(INDEX_NAME).dimension
        if dim != EMBEDDING_DIM:
            # Error común: mismatch de dimensiones entre el modelo y el índice
            raise SystemExit(
                f"El índice '{INDEX_NAME}' tiene dimensión {dim}, pero el modelo de "
                f"embeddings genera {EMBEDDING_DIM}. Borralo o usá otro INDEX_NAME."
            )
        log.info("El índice '%s' ya existe (dimensión %d). Nada que hacer.", INDEX_NAME, dim)
        return

    log.info("Creando índice Serverless '%s' (%s/%s, dim=%d)...",
             INDEX_NAME, PINECONE_CLOUD, PINECONE_REGION, EMBEDDING_DIM)
    pc.create_index(
        name=INDEX_NAME,
        dimension=EMBEDDING_DIM,
        metric="cosine",
        spec=ServerlessSpec(cloud=PINECONE_CLOUD, region=PINECONE_REGION),
    )
    while not pc.describe_index(INDEX_NAME).status["ready"]:
        time.sleep(1)
    log.info("Índice listo.")


if __name__ == "__main__":
    require_env("PINECONE_API_KEY")
    ensure_index(Pinecone())
