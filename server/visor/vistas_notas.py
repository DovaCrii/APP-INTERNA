"""API de las notas de una versión (ADR 0057). Solo en SOFOS Viewer.

Sin sesión: 401. Mandante, no miembro, versión o nota no visible: el mismo 404. Los cambios son POST con CSRF.
"""

from __future__ import annotations

from functools import wraps

from accounts import roles
from accounts.models import Membership
from core import formato, seguridad
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from visor import lecturas_viewer as lecturas
from visor import notas, visibilidad
from visor.models import Nota, PaqueteVisor
from visor.servicios import ErrorVisor


def _error(estado: int, mensaje: str) -> JsonResponse:
    return JsonResponse({"error": mensaje}, status=estado)


def _no_existe(request) -> JsonResponse:
    seguridad.registrar(seguridad.ACCESO_DENEGADO, request, estado=404)
    return _error(404, "No existe.")


def _api(vista):
    """Sesión, versión visible y disponible, y errores: `vista(request, paquete, membresia, ...)`."""

    @wraps(vista)
    def envoltura(request, codigo, archivo: int, version: int, **kwargs):
        if not request.user.is_authenticated:
            respuesta = _error(401, "Su sesión venció. Ingrese de nuevo.")
        else:
            respuesta = _atender(vista, request, codigo, archivo, version, kwargs)
        respuesta["Cache-Control"] = "private, no-store"
        return respuesta

    #: sesión limitada (clave temporal o segundo factor pendiente): 401 y nunca redirige
    envoltura.codigo_restringido = 401
    return envoltura


def _atender(vista, request, codigo, archivo, version, kwargs):
    membresia = (
        Membership.objects.select_related("project")
        .filter(user=request.user, project__codigo=codigo)
        .first()
    )
    if membresia is None or not roles.puede(membresia.rol, "visor.ver"):
        return _no_existe(request)
    paquete = (
        PaqueteVisor.objects.select_related("archivo__project", "declaracion_sistema")
        .filter(archivo_id=archivo, archivo__project_id=membresia.project_id, version=version)
        .first()
    )
    if (
        paquete is None
        or paquete.estado != PaqueteVisor.PUBLICADO
        or not visibilidad.ve(membresia, paquete)
    ):
        return _no_existe(request)
    try:
        return vista(request, paquete, membresia, **kwargs)
    except notas.NotaNoVisible:
        return _no_existe(request)
    except notas.NotaCambiada as e:
        return _error(409, str(e))
    except ErrorVisor as e:
        return _error(422, str(e))


def _mismo_sistema(project, origen: PaqueteVisor, actual: PaqueteVisor) -> bool:
    """¿Se puede llevar una posición de `origen` a `actual`? Solo si ambas se declararon en el sistema."""
    if origen.pk == actual.pk:
        return True
    return bool(project.sistema_nombre) and all(
        lecturas.declaracion_de(p) is True for p in (origen, actual)
    )


def _fila(nota: Nota, actual: PaqueteVisor, ctx: notas.Contexto) -> dict:
    documento = nota.documento
    propia = nota.autor_id == ctx.membresia.user_id
    fila = {
        "id": str(nota.uuid),
        "codigo": notas.codigo_de(nota),
        "estado": nota.estado,
        "compartida": nota.compartida,
        "propia": propia,
        "rev": nota.rev,
        "version": nota.paquete.version,
        "fecha": formato.fecha_hora_cl(nota.enviada_en or nota.creada),
        "texto": documento["texto"],
        "ancla": documento["ancla"],
        "vista": documento["vista"],
        "origen_local_m": documento["paquete"]["origen_local_m"],
        "mismo_sistema": _mismo_sistema(actual.archivo.project, nota.paquete, actual),
        "historial": [
            {"accion": e.accion, "texto": e.texto, "fecha": formato.fecha_hora_cl(e.fecha)}
            for e in nota.eventos.all()
        ],
        "acciones": notas.acciones_de(nota, ctx),
    }
    # al compartir, los demás revisores no saben quién la escribió
    if propia or ctx.publica:
        fila["autor"] = lecturas.nombre_de(nota.autor)
    return fila


@_api
@require_http_methods(["GET", "HEAD", "POST"])
def coleccion(request, paquete, membresia):
    if request.method == "POST":
        nota, creada = notas.crear(paquete, membresia, request.user, notas.leer_json(request.body))
        return JsonResponse({"id": str(nota.uuid)}, status=201 if creada else 200)
    ctx = notas.contexto(membresia, paquete.archivo.project)
    filas = [
        _fila(n, paquete, ctx)
        for n in notas.listar(paquete, membresia).select_related("paquete__declaracion_sistema")
    ]
    return JsonResponse({"version": paquete.version, "crear": ctx.puede_editar(paquete),
                         "publica": ctx.publica, "notas": filas})  # fmt: skip


@_api
@require_http_methods(["POST"])
def accion(request, paquete, membresia, uuid, accion: str):
    nota = notas.actuar(
        paquete, membresia, request.user, uuid, accion, notas.leer_json(request.body)
    )
    return JsonResponse({"id": str(uuid), "borrada": nota is None})
