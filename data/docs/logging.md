---
doc_id: logging
categoria: observabilidad
---
# logging: registro de eventos en Python

El módulo estándar `logging` permite registrar lo que hace un programa con distintos niveles de importancia, en lugar de usar `print`. Los mensajes se pueden filtrar por nivel, formatear con fecha y hora, y enviar a la consola, a archivos o a servicios externos.

## Niveles

Los niveles, de menor a mayor gravedad, son `DEBUG`, `INFO`, `WARNING`, `ERROR` y `CRITICAL`. Un logger solo emite los mensajes cuyo nivel sea igual o mayor al configurado. Por defecto el nivel raíz es `WARNING`, por eso los mensajes `INFO` no aparecen si no se configura otro nivel.

## Configuración básica

`logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")` configura el logger raíz en una sola línea. Cada módulo suele crear su propio logger con `logging.getLogger(__name__)`, lo que permite saber de qué parte del código viene cada mensaje.

## Buenas prácticas

Conviene pasar los valores como argumentos, `logger.info("Procesados %d documentos", n)`, en vez de armar el texto con f-strings: así el formateo solo ocurre si el mensaje se emite. Para registrar una excepción con su traza completa se usa `logger.exception("mensaje")` dentro de un bloque `except`. Nunca se deben registrar secretos como contraseñas o API keys.
