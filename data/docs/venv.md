---
doc_id: venv
categoria: entorno
---
# venv y pip: entornos virtuales y dependencias

Un entorno virtual es una carpeta aislada con su propio intérprete de Python y sus propios paquetes instalados. Sirve para que cada proyecto tenga sus versiones de librerías sin chocar con otros proyectos ni con el Python del sistema.

## Crear y activar un entorno

El módulo estándar `venv` crea el entorno con `python -m venv .venv`. En Linux y macOS se activa con `source .venv/bin/activate`; en Windows, con `.venv\Scripts\activate`. Mientras está activo, `python` y `pip` apuntan al entorno. Para salir se ejecuta `deactivate`. La carpeta `.venv` no se sube al repositorio: se agrega al `.gitignore`.

## Instalar y fijar dependencias

`pip install paquete` instala una librería desde PyPI. `pip freeze > requirements.txt` guarda la lista exacta de versiones instaladas, y `pip install -r requirements.txt` las reinstala en otra máquina. Esto hace reproducible el proyecto. Herramientas como Poetry y uv gestionan además un archivo de bloqueo (lock file) que fija también las dependencias indirectas.

## Variables de entorno y secretos

Las API keys no se escriben en el código. Se guardan en un archivo `.env` que no se sube a Git, y se cargan con la librería `python-dotenv` mediante `load_dotenv()`. Luego se leen con `os.getenv("NOMBRE")`. Es buena práctica incluir un `.env.example` con los nombres de las variables pero sin los valores reales.
