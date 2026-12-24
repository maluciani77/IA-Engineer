"""Observabilidad: envía una traza por ejecución (con cada nodo y llamada al LLM).

Proveedor según OBSERVABILITY_PROVIDER:
- phoenix (default): Arize Phoenix vía OpenTelemetry + OpenInference. La
  instrumentación de LangChain captura cada nodo de LangGraph, cada agente,
  cada herramienta y cada llamada al LLM con sus tokens. Phoenix calcula el
  costo a partir de esos tokens.
- langsmith: LangChain envía las trazas solo con las variables LANGSMITH_*.
- none: sin trazas.
"""

import logging
import os

log = logging.getLogger("observability")


def init_observability() -> str:
    provider = os.getenv("OBSERVABILITY_PROVIDER", "phoenix").lower()

    if provider == "phoenix":
        from openinference.instrumentation.langchain import LangChainInstrumentor
        from phoenix.otel import register

        tracer_provider = register(
            project_name=os.getenv("PHOENIX_PROJECT_NAME", "mi-api-agente"),
            endpoint=os.getenv("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006/v1/traces"),
            batch=True,      # exporta en segundo plano: no agrega latencia a las requests
            verbose=False,
        )
        LangChainInstrumentor().instrument(tracer_provider=tracer_provider)
        log.info("Trazas enviadas a Arize Phoenix (%s)", os.getenv("PHOENIX_COLLECTOR_ENDPOINT", "localhost:6006"))

    elif provider == "langsmith":
        os.environ.setdefault("LANGSMITH_TRACING", "true")
        if not os.getenv("LANGSMITH_API_KEY"):
            log.warning("OBSERVABILITY_PROVIDER=langsmith pero falta LANGSMITH_API_KEY")
        log.info("Trazas enviadas a LangSmith (proyecto %s)", os.getenv("LANGSMITH_PROJECT", "default"))

    else:
        log.info("Observabilidad desactivada")
    return provider


def trace_config(job_id: str, consulta: str) -> dict:
    """Metadata y tags que aparecen en cada traza, para filtrarlas en el dashboard."""
    return {
        "run_name": "orquestador",
        "tags": ["api", "multi-agente"],
        "metadata": {"job_id": job_id, "consulta": consulta[:200]},
    }
