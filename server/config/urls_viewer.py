"""Rutas de SOFOS Viewer (ADR 0054): entrada, Personas y Archivos 3D. Nada más existe."""

from django.http import JsonResponse
from django.urls import include, path
from portal import (
    cargar_vistas,
    crear_cuenta,
    cuenta,
    cuentas_viewer,
    ingreso,
    invitacion,
    viewer_vistas,
)
from portal.convertidor import PREFIJO, RUTAS_PERSONAS


def health(request):
    return JsonResponse({"ok": True})


health.sin_no_store = True  # sonda sin datos: queda fuera de `no-store` (portal.acceso)


handler404 = "portal.acceso.pagina_404"

_PORTAL = [
    path("", ingreso.ingresar, name="portada"),
    path("ingresar/", ingreso.ingresar, name="ingresar"),
    path("salir/", ingreso.salir, name="salir"),
    path("invitacion/", invitacion.aceptar, name="invitacion"),
    path("crear-cuenta/", crear_cuenta.crear, name="crear_cuenta"),
    path("ingresar/codigo/", cuenta.codigo, name="codigo"),
    path("cuenta/contrasena/", cuenta.contrasena, name="contrasena"),
    path("cuenta/segundo-factor/", cuenta.segundo_factor, name="segundo_factor"),
    path("inicio/", viewer_vistas.inicio, name="inicio"),
    path("cargar/", cargar_vistas.cargar, name="cargar"),
    path("cuentas/<int:uid>/", cuentas_viewer.asignar, name="cuenta_asignar"),
    path("cuentas/<int:uid>/rechazar/", cuentas_viewer.rechazar, name="cuenta_rechazar"),
    path(
        PREFIJO,
        include(
            [
                path("", viewer_vistas.resumen, name="resumen"),
                path("cargar/", cargar_vistas.proyecto, name="cargar_proyecto"),
                path("datos/", cargar_vistas.datos, name="datos"),
                path("unidad/", cargar_vistas.unidad, name="unidad"),
                path("sistema/", cargar_vistas.sistema, name="sistema"),
                *RUTAS_PERSONAS,
                path("personas/<int:mid>/accesos/", viewer_vistas.accesos, name="personas_accesos"),
            ]
        ),
    ),
]

urlpatterns = [
    path("health/", health),
    path("", include((_PORTAL, "portal"))),
    path(f"{PREFIJO}visor/", include("visor.urls_viewer")),
]
