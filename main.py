"""Pruebas del sistema RAG: una pregunta con respuesta en los documentos y una trampa."""

import asyncio
import logging
import sys

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel

from ingest import ingest
from rag import NO_SE, RAGSystem, get_llm

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")

PRUEBAS = [
    {
        "tipo": "Respuesta en los documentos",
        "pregunta": "¿Cómo limito cuántas corrutinas se ejecutan a la vez para respetar el rate limit de una API?",
        "espera_respuesta": True,
    },
    {
        "tipo": "Pregunta trampa (no está en los documentos)",
        "pregunta": "¿Cuál es la capital de Australia y cuántos habitantes tiene?",
        "espera_respuesta": False,
    },
]


async def run(llm: BaseChatModel, embeddings: Embeddings | None = None, **ingest_kwargs) -> bool:
    store = ingest(embeddings=embeddings, **ingest_kwargs)
    rag = RAGSystem(store, llm)
    todo_ok = True

    for prueba in PRUEBAS:
        print(f"\n===== {prueba['tipo']} =====")
        print(f"Pregunta: {prueba['pregunta']}")
        r = await rag.get_rag_response(prueba["pregunta"])
        print(r.model_dump_json(indent=2))

        if prueba["espera_respuesta"]:
            ok = r.encontrado and NO_SE.lower() not in r.respuesta.lower() and bool(r.referencias)
        else:
            ok = not r.encontrado and NO_SE.lower() in r.respuesta.lower() and not r.referencias
        todo_ok &= ok
        print("Resultado:", "OK" if ok else "FALLÓ")

    print("\nTodas las pruebas pasaron." if todo_ok else "\nAlguna prueba falló.")
    return todo_ok


if __name__ == "__main__":
    sys.exit(0 if asyncio.run(run(get_llm())) else 1)
