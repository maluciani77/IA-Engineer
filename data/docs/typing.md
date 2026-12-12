---
doc_id: typing
categoria: tipado
---
# typing: anotaciones de tipo en Python

Las anotaciones de tipo (type hints) indican qué tipo de dato espera y devuelve una función, por ejemplo `def saludar(nombre: str) -> str:`. Python no las verifica al ejecutar: sirven como documentación y para que herramientas como mypy, pyright o los editores detecten errores antes de correr el código.

## Tipos genéricos y uniones

Desde Python 3.9 se pueden usar los tipos de colección directamente: `list[str]`, `dict[str, int]`, `tuple[int, ...]`. Desde Python 3.10, una unión se escribe con barra: `int | None` significa que el valor puede ser un entero o `None`, reemplazando a `Optional[int]`.

## Herramientas del módulo typing

`Literal` restringe a valores exactos, `TypedDict` describe diccionarios con claves conocidas, `Protocol` define interfaces por estructura (duck typing) y `Callable` describe funciones. `Any` desactiva la verificación para un valor y conviene usarlo lo menos posible.

## Sintaxis nueva en Python 3.12

Python 3.12 incorporó una sintaxis más simple para genéricos: `def primero[T](items: list[T]) -> T:` declara la variable de tipo `T` directamente en la función, sin `TypeVar`. También agregó la sentencia `type`, por ejemplo `type Vector = list[float]`, para definir alias de tipo.
