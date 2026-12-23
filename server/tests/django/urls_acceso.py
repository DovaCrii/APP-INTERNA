"""URLconf de PRUEBA: las rutas reales más vistas sintéticas para medir la matriz de acceso (encargo 31, T2)."""

from __future__ import annotations

from config.urls import urlpatterns as reales
from django.http import HttpResponse
from django.urls import path
from portal.acceso import vista_proyecto
from portal.urls_proyecto import PREFIJO

handler404 = "portal.acceso.pagina_404"


def sin_proteccion(request, codigo):
    """Control negativo: una vista de proyecto que no revisa la sesión."""
    return HttpResponse("abierta")


@vista_proyecto("administracion.membresias")
def solo_administracion(request, project, rol):
    """No hay ruta real que dé 403 en este corte: esta vista permite medirlo."""
    return HttpResponse("administración")


urlpatterns = [
    *reales,
    path(f"{PREFIJO}sin-proteccion/", sin_proteccion, name="sin_proteccion"),
    path(f"{PREFIJO}solo-administracion/", solo_administracion, name="solo_administracion"),
]
