"""API de la subida (encargo 66, T5). Responde JSON; toda ruta exige `visor.publicar` en el proyecto pedido.

Sin sesión: 401. No miembro, proyecto inexistente o carga de otro proyecto: 404 (ADR 0043), también para una cuenta
sin aprobar. Miembro sin aprobar o sin permiso: 403. Con la
carga web apagada estas rutas no existen (404). Los cambios son POST con CSRF (cabecera `X-CSRFToken`).
"""

from __future__ import annotations

from functools import wraps

from accounts import roles, servicios
from accounts.acceso import rol_de
from core import seguridad
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_safe
from projects.models import Project

from visor import cargas
from visor.models import Carga
from visor.servicios import ErrorVisor


def _error(estado: int, mensaje: str, **datos) -> JsonResponse:
    return JsonResponse({"error": mensaje, **datos}, status=estado)


def _api(vista):
    """Permiso, proyecto y errores de todas las rutas: `vista(request, project, ...)`."""

    @wraps(vista)
    def envoltura(request, codigo, **kwargs):
        if not settings.CARGA_WEB:
            return _error(404, "No existe.")
        if not request.user.is_authenticated:
            return _error(401, "Su sesión venció. Ingrese de nuevo.")
        project = Project.objects.filter(codigo=codigo).first()
        rol = rol_de(request.user, project) if project else None
        if rol is None:
            seguridad.registrar(seguridad.ACCESO_DENEGADO, request, estado=404)
            return _error(404, "No existe.")
        if not servicios.cuenta_aprobada(request.user):
            seguridad.registrar(seguridad.ACCESO_DENEGADO, request, estado=403)
            return _error(403, "Su cuenta no está aprobada.")
        if not roles.puede(rol, "visor.publicar"):
            seguridad.registrar(seguridad.ACCESO_DENEGADO, request, estado=403)
            return _error(403, "Su rol no permite cargar archivos.")
        try:
            if "uuid" in kwargs:  # siempre dentro del proyecto pedido
                carga = Carga.objects.filter(uuid=kwargs.pop("uuid"), project=project).first()
                if carga is None:
                    return _error(404, "No existe.")
                carga.project = project
                return vista(request, carga, **kwargs)
            return vista(request, project, **kwargs)
        except cargas.ErrorCarga as e:
            return _error(e.estado, str(e), **e.datos)
        except ErrorVisor as e:
            return _error(422, str(e))
        except PermissionDenied:
            return _error(403, "Su rol no permite cargar archivos.")

    #: sesión limitada (clave temporal o segundo factor pendiente): 401 y nunca redirige
    envoltura.codigo_restringido = 401
    return envoltura


@_api
@require_http_methods(["POST"])
def crear(request, project):
    carga = cargas.crear(project, request.user, cargas.leer_pedido(request.body))
    return JsonResponse(cargas.estado_de(carga), status=201)


@_api
@require_safe
def estado(request, carga):
    return JsonResponse(cargas.estado_de(carga))


def _entero(request, nombre: str) -> int:
    valor = request.headers.get(nombre, "")
    if not (valor.isascii() and valor.isdigit() and len(valor) <= 15):
        raise cargas.ErrorCarga(f"Falta la cabecera {nombre}.", 400)
    return int(valor)


@_api
@require_http_methods(["POST"])
def parte(request, carga):
    if request.content_type != "application/octet-stream":
        return _error(415, "Se espera un cuerpo application/octet-stream.")
    cargas.recibir_parte(
        carga,
        request.user,
        request.headers.get("X-Archivo", ""),
        _entero(request, "X-Posicion"),
        request.body,
        request.headers.get("X-SHA256", ""),
        request.headers.get("X-SHA256-Anterior", ""),
    )
    carga.refresh_from_db()
    return JsonResponse(cargas.estado_de(carga))


def _accion(funcion):
    @_api
    @require_http_methods(["POST"])
    def vista(request, carga):
        funcion(carga, request.user)
        carga.refresh_from_db()
        return JsonResponse(cargas.estado_de(carga))

    return vista


terminar = _accion(cargas.terminar)
cancelar = _accion(cargas.cancelar)
reintentar = _accion(cargas.reintentar)
