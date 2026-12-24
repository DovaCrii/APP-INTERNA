"""Pantallas de Seguimiento bajo `proyectos/<codigo>/seguimiento/` (encargo 30). El POST va a su propia página."""

from __future__ import annotations

from django.urls import path, register_converter

from seguimiento import vistas, vistas_mandante
from seguimiento.convertidores import ReferenciaMandante

register_converter(ReferenciaMandante, "ref")

app_name = "seg"

urlpatterns = [
    path("incidencias/", vistas.incidencias, name="incidencias"),
    path("actividad/", vistas.actividad, name="actividad"),
    path("avance/", vistas.avance, name="avance"),
    path("avance/declarar/", vistas.declarar, name="declarar"),
    path("bandeja/", vistas.bandeja, name="bandeja"),
    path("incidencias/nueva/", vistas.crear, name="crear"),
    path("incidencias/<int:numero>/", vistas.incidencia, name="incidencia"),
    path("compartidas/", vistas_mandante.compartidas, name="compartidas"),
    path("compartidas/<ref:ref>/", vistas_mandante.compartida, name="compartida"),
]
