"""Pantallas de Seguimiento bajo `proyectos/<codigo>/seguimiento/` (encargo 30). El POST va a su propia página."""

from __future__ import annotations

from django.urls import path

from seguimiento import vistas

app_name = "seg"

urlpatterns = [
    path("incidencias/", vistas.incidencias, name="incidencias"),
    path("actividad/", vistas.actividad, name="actividad"),
    path("avance/", vistas.avance, name="avance"),
    path("avance/declarar/", vistas.declarar, name="declarar"),
    path("bandeja/", vistas.bandeja, name="bandeja"),
    path("incidencias/nueva/", vistas.crear, name="crear"),
    path("incidencias/<int:numero>/", vistas.incidencia, name="incidencia"),
]
