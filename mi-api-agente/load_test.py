"""Prueba de carga: 5 peticiones concurrentes contra la API.

    python load_test.py                 # 5 tareas normales
    python load_test.py --criticas      # 5 tareas que piden publicar (pasan por HITL)
    python load_test.py --criticas --aprobar   # además las aprueba automáticamente

Imprime la latencia de cada job y la p95 medida desde el cliente. El costo por
ejecución y la p95 de las trazas se leen en el dashboard de Phoenix/LangSmith.
"""

import argparse
import asyncio
import statistics
import time

import httpx

CONSULTAS = [
    "Compará FastAPI y Django según las reseñas: rating promedio, mediana y sentimiento.",
    "Compará Flask y Django según las reseñas: rating promedio y sentimiento.",
    "Analizá las reseñas de FastAPI: promedio, desvío y sentimiento general.",
    "¿Qué framework tiene mejor sentimiento en sus reseñas, Flask o FastAPI?",
    "Compará los tres frameworks de la base por rating promedio.",
]
TERMINALES = {"DONE", "FAILED"}


async def run_job(c: httpx.AsyncClient, consulta: str, aprobar: bool) -> dict:
    t0 = time.perf_counter()
    r = await c.post("/tasks", json={"consulta": consulta})
    r.raise_for_status()
    job_id = r.json()["job_id"]
    t_encolado = time.perf_counter() - t0
    aprobado = False
    while True:
        job = (await c.get(f"/tasks/{job_id}")).json()
        if job["status"] in TERMINALES:
            break
        if job["status"] == "WAITING_APPROVAL":
            if not aprobar:
                break
            if not aprobado:
                await c.post(f"/tasks/{job_id}/approve", json={"aprobado": True, "comentario": "load test"})
                aprobado = True
        await asyncio.sleep(0.5)
    return {"job_id": job_id, "status": job["status"], "encolado_s": t_encolado,
            "total_s": time.perf_counter() - t0}


def p95(valores: list[float]) -> float:
    if len(valores) < 2:
        return valores[0]
    return statistics.quantiles(valores, n=20, method="inclusive")[18]


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--criticas", action="store_true", help="pide publicar el reporte (activa HITL)")
    ap.add_argument("--aprobar", action="store_true", help="aprueba automáticamente las tareas en pausa")
    args = ap.parse_args()

    consultas = [c + (" Publicá el reporte." if args.criticas else "") for c in CONSULTAS]
    async with httpx.AsyncClient(base_url=args.url, timeout=30) as c:
        t0 = time.perf_counter()
        resultados = await asyncio.gather(*[run_job(c, q, args.aprobar) for q in consultas])
        total = time.perf_counter() - t0

    print(f"\n{'job_id':<34}{'estado':<18}{'encolado':>10}{'total':>9}")
    for r in resultados:
        print(f"{r['job_id']:<34}{r['status']:<18}{r['encolado_s']:>9.3f}s{r['total_s']:>8.1f}s")
    tiempos = [r["total_s"] for r in resultados]
    print(f"\n5 peticiones concurrentes en {total:.1f}s")
    print(f"Latencia: promedio {statistics.mean(tiempos):.1f}s · p95 {p95(tiempos):.1f}s (medida desde el cliente)")
    print(f"POST /tasks: máximo {max(r['encolado_s'] for r in resultados) * 1000:.0f} ms (la API no se bloquea)")


if __name__ == "__main__":
    asyncio.run(main())
