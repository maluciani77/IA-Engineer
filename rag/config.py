"""Configuración central: variables de entorno y parámetros del pipeline."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "data" / "docs"
CHUNKS_PATH = ROOT / "data" / "chunks.jsonl"  # corpus local para BM25
GOLDEN_SET_PATH = ROOT / "data" / "golden_set.json"

INDEX_NAME: str = os.getenv("INDEX_NAME", "rag-docs-python")
NAMESPACE: str = os.getenv("PINECONE_NAMESPACE", "docs-python")
PINECONE_CLOUD: str = os.getenv("PINECONE_CLOUD", "aws")
PINECONE_REGION: str = os.getenv("PINECONE_REGION", "us-east-1")

EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIM: int = 1536  # dimensión de text-embedding-3-small: debe coincidir con el índice

# Los documentos del dataset son cortos (~2.000 caracteres), así que se divide
# por secciones (~800 caracteres ≈ 200 tokens) para que cada chunk tenga una sola
# idea. Con documentación real y extensa conviene subir a 2.000-3.000 caracteres
# (≈ 500-800 tokens), el rango recomendado.
CHUNK_SIZE: int = 800
CHUNK_OVERLAP: int = 100

TOP_K: int = 5


def get_embeddings() -> Embeddings:
    """Modelo de embeddings de OpenAI (1536 dimensiones)."""
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(model=EMBEDDING_MODEL)


def require_env(*names: str) -> None:
    """Corta con un mensaje claro si falta alguna variable de entorno."""
    faltan = [n for n in names if not os.getenv(n)]
    if faltan:
        raise SystemExit(f"Faltan variables en .env: {', '.join(faltan)}")
