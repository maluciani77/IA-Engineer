"""Agente analista: procesa los datos que obtuvo el investigador.

Sus herramientas son deterministas (estadística y sentimiento por léxico), así
los números no dependen de que el LLM haga cuentas de cabeza.
"""

import re
import statistics
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

PROMPT = """Sos un agente analista de datos. Recibís datos ya investigados y los
procesás SOLO con tus herramientas.
- Usá calcular_estadisticas para cualquier número (nunca calcules de cabeza).
- Usá analizar_sentimiento sobre los textos de las reseñas.
- No busques información nueva: si faltan datos, decí exactamente cuáles.
- Devolvé una tabla breve por framework con: promedio, mediana, desvío y sentimiento."""

POSITIVAS = {"excelente", "genial", "fantástica", "fantástico", "increíble", "rápido",
             "útil", "robusto", "seguro", "ideal", "buena", "bueno", "recomendable",
             "simple", "flexible", "fácil", "enorme"}
NEGATIVAS = {"falta", "confusa", "confuso", "pesado", "lenta", "lento", "limitado",
             "desordenado", "frustrante", "sin"}


@tool
def calcular_estadisticas(valores: list[float]) -> dict[str, Any]:
    """Calcula cantidad, promedio, mediana, desvío estándar, mínimo y máximo de una
    lista de números (por ejemplo, los ratings de un framework)."""
    if not valores:
        return {"error": "La lista está vacía."}
    return {
        "n": len(valores),
        "promedio": round(statistics.mean(valores), 2),
        "mediana": statistics.median(valores),
        "desvio": round(statistics.pstdev(valores), 2),
        "min": min(valores),
        "max": max(valores),
    }


@tool
def analizar_sentimiento(textos: list[str]) -> dict[str, Any]:
    """Analiza el sentimiento de una lista de reseñas con un léxico de palabras
    positivas y negativas. Devuelve un puntaje entre -1 (muy negativo) y 1 (muy
    positivo) y cuántas reseñas son positivas, neutras o negativas."""
    if not textos:
        return {"error": "No hay textos para analizar."}
    puntajes: list[float] = []
    for texto in textos:
        palabras = re.findall(r"\w+", texto.lower())
        pos = sum(p in POSITIVAS for p in palabras)
        neg = sum(p in NEGATIVAS for p in palabras)
        puntajes.append(0.0 if pos + neg == 0 else (pos - neg) / (pos + neg))
    return {
        "puntaje_promedio": round(statistics.mean(puntajes), 2),
        "positivas": sum(p > 0 for p in puntajes),
        "neutras": sum(p == 0 for p in puntajes),
        "negativas": sum(p < 0 for p in puntajes),
    }


TOOLS = [calcular_estadisticas, analizar_sentimiento]


def build_analyst_agent(llm: BaseChatModel):
    return create_react_agent(llm, TOOLS, prompt=PROMPT, name="analyst_agent")
