"""Demo sencilla para ejecutar una consulta predeterminada y observar los updates."""
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from graph import graph

load_dotenv()
query = "Investiga tendencias de IA en educación y analiza beneficios, riesgos y mitigaciones."
state = {
    "messages": [HumanMessage(content=query)],
    "user_request": query,
    "research_result": "",
    "analysis_result": "",
    "next_agent": "researcher",
    "task_completed": False,
    "step_count": 0,
    "supervisor_feedback": "",
    "final_answer": "",
    "sources": [],
}
for update in graph.stream(state, stream_mode="updates"):
    print(update)
final = graph.invoke(state)
print("\\nFINAL:\\n", final.get("final_answer"))
