"""Recuperador híbrido: búsqueda vectorial (Pinecone) + búsqueda léxica (BM25)."""

import json
import re
from pathlib import Path

from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

try:  # LangChain >= 1.0
    from langchain_classic.retrievers import EnsembleRetriever
except ImportError:  # LangChain 0.x
    from langchain.retrievers import EnsembleRetriever

from rag.config import CHUNKS_PATH, INDEX_NAME, NAMESPACE, TOP_K, get_embeddings


def tokenizar(texto: str) -> list[str]:
    """Tokenizador para BM25: minúsculas y sin signos de puntuación."""
    return re.findall(r"\w+", texto.lower())


def load_chunks(path: Path = CHUNKS_PATH) -> list[Document]:
    if not path.exists():
        raise SystemExit(f"No existe {path}. Corré primero: python ingest.py")
    with path.open(encoding="utf-8") as f:
        return [Document(**json.loads(linea)) for linea in f]


def pinecone_retriever(k: int = TOP_K) -> BaseRetriever:
    from langchain_pinecone import PineconeVectorStore

    store = PineconeVectorStore(
        index_name=INDEX_NAME, embedding=get_embeddings(), namespace=NAMESPACE, text_key="text"
    )
    return store.as_retriever(search_kwargs={"k": k})


class RAGSystem:
    """Encapsula un EnsembleRetriever que combina BM25 y Pinecone.

    El EnsembleRetriever fusiona los dos rankings con Reciprocal Rank Fusion:
    un chunk que aparece arriba en ambas listas sube; uno que solo encuentra
    BM25 (por ejemplo, un nombre técnico exacto) igual puede entrar al top-k.
    """

    def __init__(
        self,
        k: int = TOP_K,
        weights: tuple[float, float] = (0.5, 0.5),
        vector_retriever: BaseRetriever | None = None,
        chunks: list[Document] | None = None,
    ) -> None:
        self.k = k
        self.chunks = chunks if chunks is not None else load_chunks()

        self.bm25 = BM25Retriever.from_documents(self.chunks, preprocess_func=tokenizar)
        self.bm25.k = k
        self.vector = vector_retriever or pinecone_retriever(k)

        self.ensemble = EnsembleRetriever(
            retrievers=[self.bm25, self.vector], weights=list(weights)
        )

    def search(self, query: str, mode: str = "hibrido") -> list[Document]:
        """Devuelve los top-k chunks. mode: 'hibrido' | 'vectorial' | 'bm25'."""
        retriever = {"hibrido": self.ensemble, "vectorial": self.vector, "bm25": self.bm25}[mode]
        return retriever.invoke(query)[: self.k]


if __name__ == "__main__":
    import sys

    consulta = " ".join(sys.argv[1:]) or "¿Cómo limito la concurrencia con asyncio?"
    for i, doc in enumerate(RAGSystem().search(consulta), start=1):
        m = doc.metadata
        print(f"{i}. [{m['doc_id']} · {m['categoria']} · pág. {m['pagina']}] "
              f"{doc.page_content[:90].replace(chr(10), ' ')}...")
