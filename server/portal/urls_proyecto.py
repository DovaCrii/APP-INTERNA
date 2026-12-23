"""Rutas bajo `proyectos/<codigo>/` y el convertidor `codigo` (ADR 0040 §1).

La expresión es la de `Project.codigo`; lo comprueba `tests/django/test_rutas_protegidas.py`.
"""

from __future__ import annotations

from django.urls import path, register_converter

from portal import vistas


class CodigoProyecto:
    regex = r"[A-Z0-9][A-Z0-9._-]{0,31}"

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value: str) -> str:
        return value


register_converter(CodigoProyecto, "codigo")

PREFIJO = "proyectos/<codigo:codigo>/"

urlpatterns = [path("", vistas.resumen, name="resumen")]
