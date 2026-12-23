"""Pantallas de Seguimiento bajo `proyectos/<codigo>/seguimiento/` (encargo 30). El POST va a su propia página."""

from __future__ import annotations

from django.urls import path

from seguimiento import vistas

app_name = "seg"

urlpatterns = [
    path("incidencias/", vistas.incidencias, name="incidencias"),
    path("incidencias/nueva/", vistas.crear, name="crear"),
    path("incidencias/<int:numero>/", vistas.incidencia, name="incidencia"),
]
