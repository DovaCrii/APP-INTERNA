"""Convertidor `codigo` y rutas de «Personas», comunes a la plataforma y a SOFOS Viewer (ADR 0040 §1, ADR 0054).

La expresión es la de `Project.codigo`; lo comprueba `tests/django/test_rutas_protegidas.py`.
No importa módulos de la plataforma.
"""

from __future__ import annotations

from django.urls import path, register_converter

from portal import personas


class CodigoProyecto:
    regex = r"[A-Z0-9][A-Z0-9._-]{0,31}"

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value: str) -> str:
        return value


register_converter(CodigoProyecto, "codigo")

PREFIJO = "proyectos/<codigo:codigo>/"

RUTAS_PERSONAS = [
    path("personas/", personas.lista, name="personas"),
    path("personas/invitar/", personas.invitar, name="personas_invitar"),
    path("personas/agregar/", personas.agregar, name="personas_agregar"),
    path("personas/<int:mid>/rol/", personas.cambiar_rol, name="personas_rol"),
    path("personas/<int:mid>/quitar/", personas.quitar, name="personas_quitar"),
    path(
        "personas/invitaciones/<int:iid>/enlace/",
        personas.otro_enlace,
        name="personas_otro_enlace",
    ),
    path("personas/invitaciones/<int:iid>/anular/", personas.anular, name="personas_anular"),
]
