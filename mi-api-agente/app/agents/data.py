"""Base de datos simulada de reseñas de frameworks web de Python."""

from typing import Any

FRAMEWORKS: dict[str, dict[str, Any]] = {
    "fastapi": {
        "nombre": "FastAPI",
        "lanzamiento": 2018,
        "tipo": "API asíncrona basada en type hints y Pydantic",
        "resenas": [
            {"rating": 5, "texto": "Excelente rendimiento y la documentación automática es genial."},
            {"rating": 5, "texto": "Muy rápido de aprender, la validación con Pydantic es fantástica."},
            {"rating": 4, "texto": "Muy bueno para APIs, aunque le falta un panel de administración."},
            {"rating": 3, "texto": "Bueno, pero para proyectos grandes la estructura queda confusa."},
            {"rating": 5, "texto": "Increíble soporte async, recomendable para microservicios."},
        ],
    },
    "django": {
        "nombre": "Django",
        "lanzamiento": 2005,
        "tipo": "Framework completo con ORM y panel de administración",
        "resenas": [
            {"rating": 5, "texto": "Excelente: trae todo incluido y el admin es muy útil."},
            {"rating": 4, "texto": "Muy robusto y seguro, ideal para proyectos grandes."},
            {"rating": 3, "texto": "Pesado para APIs simples, la curva de aprendizaje es lenta."},
            {"rating": 2, "texto": "El soporte async es limitado y la configuración es confusa."},
            {"rating": 4, "texto": "Buena documentación y comunidad enorme."},
        ],
    },
    "flask": {
        "nombre": "Flask",
        "lanzamiento": 2010,
        "tipo": "Microframework minimalista",
        "resenas": [
            {"rating": 4, "texto": "Simple y flexible, bueno para prototipos."},
            {"rating": 3, "texto": "Hay que agregar muchas extensiones, se vuelve desordenado."},
            {"rating": 4, "texto": "Fácil de aprender, muy buena documentación."},
            {"rating": 2, "texto": "Lento para cargas altas y sin validación incluida, frustrante."},
        ],
    },
}
