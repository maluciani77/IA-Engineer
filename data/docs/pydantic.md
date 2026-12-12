---
doc_id: pydantic
categoria: validacion
---
# Pydantic: validación de datos con type hints

Pydantic es una librería que valida datos a partir de las anotaciones de tipo de Python. Se define un modelo heredando de `BaseModel` y declarando cada campo con su tipo; al crear una instancia, Pydantic convierte y valida los valores, y lanza `ValidationError` si algo no cumple el esquema.

## Restricciones con Field

`Field()` agrega reglas y metadatos a un campo. `ge` y `le` fijan mínimo y máximo inclusivos (mayor o igual, menor o igual), mientras que `gt` y `lt` son estrictos. `min_length` y `max_length` limitan el largo de textos y listas. `default` define un valor por defecto y `description` documenta el campo; las librerías de LLM envían esa descripción al modelo cuando generan salidas estructuradas.

## Tipos útiles

`Literal["a", "b"]` restringe un campo a valores exactos. Un `Enum` define una lista cerrada de opciones reutilizable. `SecretStr` guarda valores sensibles, como API keys, y los muestra como asteriscos al imprimirlos o registrarlos en logs; el valor real se obtiene con `get_secret_value()`.

## Serialización

`model_dump()` convierte el modelo en un diccionario de Python y `model_dump_json()` lo convierte en un string JSON. Para validar datos que llegan como JSON se usa `Modelo.model_validate_json(texto)`, y para diccionarios `Modelo.model_validate(datos)`. Pydantic v2 tiene su núcleo escrito en Rust (pydantic-core), lo que lo hace mucho más rápido que la versión 1.
