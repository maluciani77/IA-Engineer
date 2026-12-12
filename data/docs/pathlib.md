---
doc_id: pathlib
categoria: archivos
---
# pathlib: rutas de archivos orientadas a objetos

`pathlib` es el módulo estándar para trabajar con rutas de archivos y carpetas como objetos, en lugar de manipular strings con `os.path`. La clase principal es `Path`, que funciona igual en Windows, Linux y macOS.

## Construir rutas

`Path("data") / "docs" / "archivo.md"` une partes de una ruta con el operador `/`. `Path.home()` devuelve la carpeta del usuario y `Path.cwd()` la carpeta actual. Cada ruta expone partes útiles: `.name` es el nombre completo del archivo, `.stem` el nombre sin extensión, `.suffix` la extensión y `.parent` la carpeta que lo contiene.

## Leer, escribir y buscar

`ruta.read_text(encoding="utf-8")` lee un archivo de texto completo y `ruta.write_text(contenido, encoding="utf-8")` lo escribe. `ruta.exists()` indica si existe y `ruta.mkdir(parents=True, exist_ok=True)` crea una carpeta junto con sus carpetas padre sin fallar si ya existe. Para buscar archivos, `Path("data").glob("*.md")` recorre una carpeta y `rglob("*.md")` lo hace de forma recursiva en todas las subcarpetas.
