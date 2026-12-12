"""Cadena RAG asíncrona con LCEL: recuperación en ChromaDB + generación grounded.

    pregunta ─► retriever (ChromaDB, top-3) ─► formateo ─► prompt ─► LLM ─► PydanticOutputParser
"""

import logging
import os

from langchain_core.documents import Document
from langchain_core.exceptions import OutputParserException
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable, RunnableLambda, RunnablePassthrough
from langchain_core.vectorstores import VectorStore
from pydantic import BaseModel, Field

from config import TOP_K

log = logging.getLogger("rag")

NO_SE = "No lo sé"


class RAGResponse(BaseModel):
    """Respuesta estructurada del sistema RAG."""

    respuesta: str = Field(description=f"Respuesta a la pregunta, o exactamente '{NO_SE}' si el contexto no la contiene.")
    referencias: list[str] = Field(
        default_factory=list,
        description="Nombres de los archivos fuente del CONTEXTO usados para responder. Vacía si la respuesta es 'No lo sé'.",
    )
    encontrado: bool = Field(description="true si la respuesta está en el contexto; false si no.")


parser = PydanticOutputParser(pydantic_object=RAGResponse)

prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        "Sos un asistente técnico. Respondé SOLO con la información del CONTEXTO.\n"
        "Reglas:\n"
        f"- Si la respuesta no está en el contexto, respondé exactamente \"{NO_SE}\", "
        "con referencias vacías y encontrado=false. No uses conocimiento propio.\n"
        "- No completes con suposiciones aunque el tema te resulte conocido.\n"
        "- En referencias, poné solo los nombres de archivo (campo [fuente]) que usaste.\n\n"
        "{format_instructions}",
    ),
    ("human", "CONTEXTO:\n{contexto}\n\nPREGUNTA: {pregunta}"),
]).partial(format_instructions=parser.get_format_instructions())


def format_docs(docs: list[Document]) -> str:
    """Une los fragmentos recuperados marcando la fuente de cada uno."""
    return "\n\n---\n\n".join(f"[fuente: {d.metadata['fuente']}]\n{d.page_content}" for d in docs)


def get_llm() -> BaseChatModel:
    provider = os.getenv("LLM_PROVIDER", "openai").lower()
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"), temperature=0)
    raise ValueError(f"LLM_PROVIDER no soportado: {provider!r}")


class RAGSystem:
    def __init__(self, vectorstore: VectorStore, llm: BaseChatModel, k: int = TOP_K) -> None:
        self.retriever = vectorstore.as_retriever(search_kwargs={"k": k})
        generacion = (prompt | llm | parser).with_retry(
            retry_if_exception_type=(OutputParserException,), stop_after_attempt=2
        )
        # La cadena devuelve también los documentos, para validar las referencias.
        self.chain: Runnable = (
            {"docs": self.retriever, "pregunta": RunnablePassthrough()}
            | RunnablePassthrough.assign(contexto=RunnableLambda(lambda x: format_docs(x["docs"])))
            | RunnablePassthrough.assign(respuesta=generacion)
        )

    async def get_rag_response(self, query: str) -> RAGResponse:
        """Busca en ChromaDB, arma el prompt, llama al LLM de forma asíncrona y parsea."""
        resultado = await self.chain.ainvoke(query)
        fuentes = {d.metadata["fuente"] for d in resultado["docs"]}
        respuesta: RAGResponse = resultado["respuesta"]
        log.info("Recuperados %d fragmentos de: %s", len(resultado["docs"]), sorted(fuentes))

        # Guardrail determinista: descartar referencias que no estaban en el contexto.
        inventadas = [r for r in respuesta.referencias if r not in fuentes]
        if inventadas:
            log.warning("Se descartan referencias que no estaban en el contexto: %s", inventadas)
            respuesta.referencias = [r for r in respuesta.referencias if r in fuentes]
        return respuesta


async def get_rag_response(query: str) -> RAGResponse:
    """Atajo funcional: usa la base persistida y el LLM configurado en .env."""
    from ingest import get_vectorstore

    return await RAGSystem(get_vectorstore(), get_llm()).get_rag_response(query)
