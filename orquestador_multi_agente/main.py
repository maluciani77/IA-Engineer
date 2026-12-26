import os
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from graph import graph

load_dotenv()

def main():
    request = input("¿Qué quieres investigar y analizar? ").strip()
    if not request:
        request = "Investiga tendencias de uso de inteligencia artificial en educación y analiza beneficios y riesgos."
    initial_state = {
        "messages": [HumanMessage(content=request)],
        "user_request": request,
        "research_result": "",
        "analysis_result": "",
        "next_agent": "researcher",
        "task_completed": False,
        "step_count": 0,
        "supervisor_feedback": "",
        "final_answer": "",
        "sources": [],
    }
    print("\n--- Flujo de delegación ---")
    result = None
    for snapshot in graph.stream(initial_state, stream_mode="values"):
        result = snapshot
        print("\n[ESTADO ACTUAL]")
        print("Supervisor eligió:", snapshot.get("next_agent"), "| paso:", snapshot.get("step_count"))
        if snapshot.get("research_result"):
            print("Investigación recibida.")
        if snapshot.get("analysis_result"):
            print("Análisis recibido.")
    print("\n========== RESPUESTA FINAL ==========\n")
    print(result.get("final_answer") or result.get("analysis_result") or "No se produjo una respuesta final.")

if __name__ == "__main__":
    main()
