---
doc_id: asyncio
categoria: concurrencia
---
# asyncio: programación asíncrona en Python

`asyncio` es la librería estándar de Python para escribir código concurrente con la sintaxis `async`/`await`. Está pensada para tareas limitadas por entrada/salida (I/O-bound), como llamadas a APIs, consultas a bases de datos o lectura de red, donde el programa pasa la mayor parte del tiempo esperando.

## Corrutinas y event loop

Una función definida con `async def` es una corrutina. Al llamarla no se ejecuta: devuelve un objeto corrutina que el event loop ejecuta. La palabra `await` suspende la corrutina actual hasta que termine la operación esperada y, mientras tanto, el event loop ejecuta otras tareas. El punto de entrada habitual es `asyncio.run(main())`, que crea el event loop, ejecuta la corrutina y lo cierra al terminar.

## Ejecutar tareas en paralelo

`asyncio.gather(*corrutinas)` lanza varias corrutinas de forma concurrente y devuelve sus resultados en el mismo orden en que se pasaron. Con `return_exceptions=True`, una excepción en una tarea se devuelve como resultado en lugar de cancelar todo el grupo. `asyncio.TaskGroup`, disponible desde Python 3.11, es una alternativa estructurada: si una tarea falla, cancela las demás.

## Limitar la concurrencia y los tiempos

`asyncio.Semaphore(n)` limita cuántas corrutinas entran a la vez a una sección de código; se usa con `async with semaforo:` y es la forma típica de respetar los rate limits de una API. `asyncio.timeout(segundos)`, disponible desde Python 3.11, cancela la operación si supera el tiempo indicado y lanza `TimeoutError`.

## Error común: bloquear el event loop

Llamar a una función bloqueante, como `time.sleep()` o `requests.get()`, dentro de una corrutina congela todo el event loop: ninguna otra tarea avanza. Se debe usar la versión asíncrona (`await asyncio.sleep()`, `httpx.AsyncClient`) o enviar el trabajo bloqueante a un hilo con `asyncio.to_thread()`.
