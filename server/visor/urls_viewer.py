"""Archivos 3D en SOFOS Viewer (ADR 0054): la página y los datos son los de la plataforma; las pantallas, propias."""

from django.urls import path

from visor import entrega, miniaturas, vistas, vistas_viewer

app_name = "visor"

_VERSION = "<int:archivo>/<int:version>/"

urlpatterns = [
    path("", vistas_viewer.lista, name="visor"),
    path("<int:archivo>/", vistas.abrir, name="abrir"),
    path("<int:archivo>/detalle/", vistas_viewer.detalle, name="detalle"),
    path(f"{_VERSION}revision/", vistas_viewer.revision, name="revision"),
    path(f"{_VERSION}emitir/", vistas_viewer.emitir, name="emitir"),
    path(f"{_VERSION}compartir/", vistas_viewer.compartir, name="compartir"),
    path(f"{_VERSION}cerrar/", vistas_viewer.cerrar, name="cerrar"),
    path(f"{_VERSION}reabrir/", vistas_viewer.reabrir, name="reabrir"),
    path(f"{_VERSION}retirar/", vistas_viewer.retirar, name="retirar"),
    path(f"{_VERSION}quitar/<int:mid>/", vistas_viewer.quitar, name="quitar"),
    path("miniatura/<uuid:uuid>/", miniaturas.miniatura, name="miniatura"),
    path("datos/<uuid:uuid>/<path:ruta>", entrega.datos, name="datos"),
]
