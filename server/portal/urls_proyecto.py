"""Rutas de la plataforma bajo `proyectos/<codigo>/` (ADR 0040 §1)."""

from __future__ import annotations

from django.urls import path

from portal import vistas
from portal.convertidor import PREFIJO, RUTAS_PERSONAS, CodigoProyecto

__all__ = ["PREFIJO", "CodigoProyecto", "urlpatterns"]

urlpatterns = [path("", vistas.resumen, name="resumen"), *RUTAS_PERSONAS]
