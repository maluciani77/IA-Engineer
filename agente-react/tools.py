"""Herramientas del agente: simulan consultas a una base de datos de pedidos.

El LLM decide qué herramienta usar leyendo SOLO el docstring, por eso cada
uno explica cuándo usarla, qué recibe, qué devuelve y qué hacer si falla.
"""

from typing import Any

from langchain_core.tools import tool

# --- "Base de datos" simulada -------------------------------------------------
CLIENTES: dict[int, str] = {
    101: "Juan Pérez",
    102: "Ana Gómez",
    103: "Carlos Díaz",
}

PEDIDOS: dict[int, list[dict[str, Any]]] = {
    101: [
        {"pedido_id": 5001, "fecha": "2026-09-14", "monto": 3200},
    ],
    102: [
        {"pedido_id": 5010, "fecha": "2026-08-02", "monto": 4000},
        {"pedido_id": 5023, "fecha": "2026-10-11", "monto": 6500},
        {"pedido_id": 5047, "fecha": "2026-11-28", "monto": 4000},
    ],
    103: [],
}

DETALLES: dict[int, dict[str, Any]] = {
    5001: {"items": ["Teclado mecánico"], "estado": "entregado"},
    5010: {"items": ["Monitor 24\""], "estado": "entregado"},
    5023: {"items": ["Notebook 14\"", "Funda"], "estado": "entregado"},
    5047: {"items": ["Mouse inalámbrico", "Auriculares"], "estado": "en camino"},
}


# --- Herramientas -------------------------------------------------------------
@tool
def buscar_cliente(nombre: str) -> dict[str, Any]:
    """Busca un cliente por su nombre y devuelve su cliente_id.

    Usala SIEMPRE que el usuario mencione a un cliente por nombre y no por ID,
    porque las demás herramientas necesitan el cliente_id numérico.

    Args:
        nombre: nombre o apellido del cliente (ej. "Ana" o "Ana Gómez").

    Returns:
        {"coincidencias": [{"cliente_id": int, "nombre": str}, ...]}.
        Si hay más de una coincidencia, pedile al usuario que aclare cuál es.
        Si no hay ninguna, devuelve un "error": avisale al usuario o probá
        con otra variante del nombre.
    """
    termino = nombre.strip().lower()
    coincidencias = [
        {"cliente_id": cid, "nombre": n}
        for cid, n in CLIENTES.items()
        if termino in n.lower()
    ]
    if not coincidencias:
        return {"error": f"No existe ningún cliente que coincida con '{nombre}'."}
    return {"coincidencias": coincidencias}


@tool
def buscar_pedidos(cliente_id: int) -> dict[str, Any]:
    """Devuelve la cantidad de pedidos, el monto total y la lista de pedidos
    de un cliente, ordenados del más antiguo al más reciente.

    Usala cuando el usuario pregunte cuántos pedidos tiene un cliente, cuánto
    gastó en total, o cuál fue su pedido más reciente o "el último".

    Args:
        cliente_id: ID numérico del cliente (ej. 102). Si solo tenés el nombre,
            primero usá buscar_cliente.

    Returns:
        {"cliente_id", "pedidos", "total", "lista": [{"pedido_id", "fecha", "monto"}]}
        o {"error": ...} si el cliente no existe.
    """
    if cliente_id not in CLIENTES:
        return {
            "error": f"El cliente_id {cliente_id} no existe. "
            "Verificá el ID con buscar_cliente o pedile el dato al usuario."
        }
    lista = PEDIDOS[cliente_id]
    return {
        "cliente_id": cliente_id,
        "pedidos": len(lista),
        "total": sum(p["monto"] for p in lista),
        "lista": lista,
    }


@tool
def detalle_pedido(pedido_id: int) -> dict[str, Any]:
    """Devuelve los productos y el estado de envío de un pedido puntual.

    Usala cuando el usuario quiera saber qué contenía un pedido o si ya fue
    entregado. Necesitás el pedido_id, que sale de buscar_pedidos.

    Args:
        pedido_id: ID numérico del pedido (ej. 5047).

    Returns:
        {"pedido_id", "items": [str], "estado": str} o {"error": ...}.
    """
    if pedido_id not in DETALLES:
        return {"error": f"El pedido {pedido_id} no existe."}
    return {"pedido_id": pedido_id, **DETALLES[pedido_id]}


TOOLS = [buscar_cliente, buscar_pedidos, detalle_pedido]
