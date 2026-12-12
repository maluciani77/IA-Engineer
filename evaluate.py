"""Paso 3: evalúa el recuperador con un Golden Set y calcula Precision@k y Recall@k.

- Recall@5:    1 si algún chunk del documento esperado está en el top-5; si no, 0.
- Precision@5: proporción de los 5 chunks recuperados que pertenecen al
               documento esperado (los que realmente sirven para responder).

Compara además las tres estrategias: solo BM25, solo vectorial e híbrida.
"""

import json
import logging
from dataclasses import dataclass

from rag.config import GOLDEN_SET_PATH, TOP_K, require_env
from rag.system import RAGSystem

logging.basicConfig(level=logging.WARNING)

MODOS = ("bm25", "vectorial", "hibrido")


@dataclass
class Resultado:
    pregunta: str
    esperado: str
    recuperados: list[str]

    @property
    def recall(self) -> float:
        return 1.0 if self.esperado in self.recuperados else 0.0

    @property
    def precision(self) -> float:
        if not self.recuperados:
            return 0.0
        return self.recuperados.count(self.esperado) / TOP_K


def evaluar(rag: RAGSystem, golden: list[dict[str, str]], modo: str) -> list[Resultado]:
    resultados: list[Resultado] = []
    for item in golden:
        docs = rag.search(item["pregunta"], mode=modo)
        resultados.append(Resultado(
            pregunta=item["pregunta"],
            esperado=item["documento_id_esperado"],
            recuperados=[d.metadata["doc_id"] for d in docs],
        ))
    return resultados


def promedio(valores: list[float]) -> float:
    return sum(valores) / len(valores) if valores else 0.0


def reporte(rag: RAGSystem) -> dict[str, dict[str, float]]:
    golden = json.loads(GOLDEN_SET_PATH.read_text(encoding="utf-8"))
    resumen: dict[str, dict[str, float]] = {}

    for modo in MODOS:
        res = evaluar(rag, golden, modo)
        resumen[modo] = {
            "recall": promedio([r.recall for r in res]),
            "precision": promedio([r.precision for r in res]),
        }
        if modo == "hibrido":
            print(f"\n=== Detalle por pregunta (híbrido, top-{TOP_K}) ===")
            for r in res:
                marca = "OK " if r.recall else "MISS"
                print(f"[{marca}] P@{TOP_K}={r.precision:.2f}  esperado={r.esperado:<9} "
                      f"recuperados={r.recuperados}")
                print(f"       {r.pregunta}")

    print(f"\n=== Resumen ({len(golden)} preguntas) ===")
    print(f"{'Estrategia':<12}{'Recall@' + str(TOP_K):>11}{'Precision@' + str(TOP_K):>14}")
    for modo, m in resumen.items():
        print(f"{modo:<12}{m['recall']:>11.2f}{m['precision']:>14.2f}")
    return resumen


if __name__ == "__main__":
    require_env("PINECONE_API_KEY", "OPENAI_API_KEY")
    reporte(RAGSystem())
