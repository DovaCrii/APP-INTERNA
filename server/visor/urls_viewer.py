"""Archivos 3D en SOFOS Viewer (ADR 0054): la página y los datos son los de la plataforma; las pantallas, propias."""

from django.urls import path

from visor import entrega, miniaturas, vistas, vistas_cargas, vistas_notas, vistas_viewer

app_name = "visor"

_VERSION = "<int:archivo>/<int:version>/"
_CARGA = "cargas/<uuid:uuid>/"

urlpatterns = [
    path("", vistas_viewer.lista, name="visor"),
    path("juntos/", vistas_viewer.juntos, name="juntos"),
    path("<int:archivo>/", vistas.abrir, name="abrir"),
    path("<int:archivo>/detalle/", vistas_viewer.detalle, name="detalle"),
    path(f"{_VERSION}revision/", vistas_viewer.revision, name="revision"),
    path(f"{_VERSION}emitir/", vistas_viewer.emitir, name="emitir"),
    path(f"{_VERSION}compartir/", vistas_viewer.compartir, name="compartir"),
    path(f"{_VERSION}cerrar/", vistas_viewer.cerrar, name="cerrar"),
    path(f"{_VERSION}reabrir/", vistas_viewer.reabrir, name="reabrir"),
    path(f"{_VERSION}retirar/", vistas_viewer.retirar, name="retirar"),
    path(f"{_VERSION}sistema/", vistas_viewer.sistema_version, name="sistema_version"),
    path(f"{_VERSION}quitar/<int:mid>/", vistas_viewer.quitar, name="quitar"),
    # notas ancladas (ADR 0057)
    path(f"{_VERSION}notas/", vistas_notas.coleccion, name="notas"),
    path(f"{_VERSION}notas/<uuid:uuid>/<str:accion>/", vistas_notas.accion, name="nota_accion"),
    path("<int:archivo>/organizar/", vistas_viewer.organizar, name="organizar"),
    path("carpetas/nueva/", vistas_viewer.carpeta_nueva, name="carpeta_nueva"),
    path(
        "carpetas/<int:carpeta>/renombrar/",
        vistas_viewer.carpeta_renombrar,
        name="carpeta_renombrar",
    ),
    path("miniatura/<uuid:uuid>/", miniaturas.miniatura, name="miniatura"),
    path("datos/<uuid:uuid>/<path:ruta>", entrega.datos, name="datos"),
    # carga desde la web (ADR 0055); con `JEJ_CARGA_WEB` apagada responden 404
    path("cargas/", vistas_cargas.crear, name="carga_crear"),
    path(_CARGA, vistas_cargas.estado, name="carga_estado"),
    path(f"{_CARGA}parte/", vistas_cargas.parte, name="carga_parte"),
    path(f"{_CARGA}terminar/", vistas_cargas.terminar, name="carga_terminar"),
    path(f"{_CARGA}cancelar/", vistas_cargas.cancelar, name="carga_cancelar"),
    path(f"{_CARGA}reintentar/", vistas_cargas.reintentar, name="carga_reintentar"),
]
