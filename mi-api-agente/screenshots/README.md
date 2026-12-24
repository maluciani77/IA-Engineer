# Capturas del dashboard

Guardá acá las capturas de Phoenix (http://localhost:6006) o LangSmith después de correr `python load_test.py`:

| Archivo | Qué tiene que mostrar |
|---|---|
| `01_trazas.png` | La lista de trazas del proyecto `mi-api-agente`, con las 5 ejecuciones de la prueba de carga |
| `02_traza_detalle.png` | Una traza abierta: árbol de nodos (supervisor, research_agent, analyst_agent, synthesizer) con sus llamadas al LLM |
| `03_costo.png` | El costo por ejecución (calculado por la plataforma a partir de los tokens de entrada y salida) |
| `04_latencia_p95.png` | La latencia p95 de la corrida de 5 peticiones |
| `05_hitl.png` (opcional) | Una traza de una tarea crítica que pasó por `human_approval` y `publish` |
