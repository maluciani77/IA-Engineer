# Orquestador Multi-Agente de Investigación y Análisis

Prototipo en Python con LangGraph: un **Supervisor** coordina dos agentes especializados y sintetiza la respuesta.

## Arquitectura

```mermaid
flowchart TD
    A([START]) --> S[Supervisor / Router]
    S -->|Falta evidencia| R[Agente Investigador]
    S -->|Evidencia disponible, falta análisis| N[Agente Analista]
    S -->|Rúbrica satisfecha| E([END])
    R --> S
    N --> S
```

## Estructura

```text
orquestador_multi_agente/
├── state.py
├── supervisor.py
├── graph.py
├── main.py
├── requirements.txt
├── .env.example
├── README.md
└── agents/
    ├── __init__.py
    ├── research_agent.py
    └── analyst_agent.py
```

## Topología elegida

Se utiliza una topología jerárquica con un supervisor central. El supervisor determina qué especialidad debe intervenir, evalúa si la evidencia y el análisis son suficientes y decide cuándo finalizar. Cada agente vuelve al supervisor al terminar; así se conserva el control del flujo en un único lugar.

## Estado compartido

`AgentState` hereda de `MessagesState` e incorpora campos explícitos:
- `user_request`: consigna original.
- `research_result` y `analysis_result`: contribuciones independientes.
- `next_agent`, `task_completed`, `step_count`: enrutamiento y control de parada.
- `supervisor_feedback`: feedback dirigido al próximo especialista.
- `sources` y `final_answer`: trazabilidad y resultado final.

Los agentes reciben la solicitud y los campos relevantes, no metadata innecesaria. Los resultados se guardan en el estado, evitando depender únicamente del historial de mensajes.

## Herramientas y modo demo

El investigador usa `research_search`. Con `TAVILY_API_KEY` consulta Tavily; sin ella, la herramienta devuelve un mensaje de búsqueda simulada y claramente etiquetada, para poder probar la delegación sin fingir que se consultaron fuentes reales. El analista usa `basic_data_validation`, que cuenta palabras/caracteres y verifica si el resultado está vacío.

## Validación y prevención de loops

El supervisor aplica una rúbrica: evidencia relevante, análisis conectado con la evidencia y una síntesis clara y cautelosa. `step_count` limita la iteración a cinco pasos; si se alcanza el máximo y existe análisis, fuerza el cierre con los resultados disponibles. El router también tiene una ruta de fallback determinista.

## Instalación y ejecución

Requiere Python 3.10+.

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # Windows
# cp .env.example .env   # macOS/Linux
```

Edita `.env` y agrega `OPENAI_API_KEY`. Para búsqueda real agrega `TAVILY_API_KEY`. Sin Tavily, la herramienta de investigación queda en modo demo.

Ejecuta:

```bash
python main.py
```

Prueba sugerida: **“Investiga tendencias de uso de IA en educación y analiza beneficios, riesgos y posibles medidas de mitigación.”** La consola muestra los nodos por los que pasa la ejecución.

## Diagrama PNG

Con el grafo compilado se puede exportar el diagrama:

```python
from graph import graph
png = graph.get_graph().draw_mermaid_png()
with open("graph.png", "wb") as f:
    f.write(png)
```

## Demo en video / notebook

Para la demo, ejecuta `python main.py` con la consulta sugerida y graba la terminal. Muestra el primer enrutamiento al investigador, el retorno al supervisor, la delegación al analista y la respuesta final. Alternativamente, usa `graph.stream(..., stream_mode="updates")` en un notebook para visualizar cada actualización.

## Limitaciones

- La búsqueda simulada sirve para demostrar el flujo, no para producir una investigación factual.
- Se requiere una API key de OpenAI para las llamadas al modelo.
- Es un prototipo educativo; en producción se sumarían retries, logging, manejo de errores, validación de citas y límites de costo/tiempo.
