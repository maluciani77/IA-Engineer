"""Configuración compartida por la ingesta y la consulta.

El mismo modelo de embeddings se usa para indexar y para consultar: si no
coinciden, las distancias no tienen sentido (error #1 de RAG).
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings

load_dotenv()

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
PERSIST_DIR = ROOT / "vectorstore"
COLLECTION_NAME = "docs_python"

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
CHUNK_SIZE_TOKENS = 500
CHUNK_OVERLAP_TOKENS = 50
TOP_K = 3  # entre 3 y 5: evita el "contexto infinito" y el efecto lost in the middle


def get_embeddings() -> Embeddings:
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(model=EMBEDDING_MODEL)
