"""API django-ninja del registro de documentos y de la administración de membresías.

Autenticación por sesión de Django (con CSRF en las rutas autenticadas). No hay auto-registro: las
cuentas las crea un administrador fuera de esta API (`manage.py cuenta`). No miembro o proyecto inexistente -> 404 idéntico
(ADR 0043 D1); miembro sin permiso para la acción -> 403.
"""

from __future__ import annotations

import re

from accounts import acceso, bloqueo, roles, totp
from accounts import servicios as cuentas
from accounts.models import Membership, User
from core import seguridad
from core.entradas import rechazar_nulos
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import ValidationError
from django.db.models import OuterRef, Subquery
from django.http import FileResponse, Http404, JsonResponse
from django.middleware.csrf import CsrfViewMiddleware, get_token
from ninja import File, Form, NinjaAPI, Schema, Status, UploadedFile
from ninja.security import django_auth

from registro import almacen, servicios
from registro.models import Entregable, Revision

api = NinjaAPI(
    title="APP-INTERNA registro",
    version="1",
    auth=django_auth,
    urls_namespace="registro",
    openapi_url=None,  # sin documentación publicada (tampoco /docs): el repo es la referencia
)
api.add_decorator(rechazar_nulos)

_ESTADO_CARGA = {
    "demasiado-grande": 413,
    "extension-no-aceptada": 415,
    "mime-no-coincide": 415,
    "firma-no-coincide": 415,
    "no-es-texto": 415,
}


def _json(request, status: int, detalle: str, **extra):
    return JsonResponse({"detalle": detalle, **extra}, status=status)


@api.exception_handler(acceso.SinPermiso)
def _sin_permiso(request, exc):
    seguridad.registrar(seguridad.ACCESO_DENEGADO, request, estado=403)
    return _json(request, 403, "Sin permiso para esta acción.")


@api.exception_handler(acceso.NoMiembro)
def _no_miembro(request, exc):
    seguridad.registrar(seguridad.ACCESO_DENEGADO, request, estado=404)
    return _json(request, 404, "No encontrada.")


@api.exception_handler(almacen.CargaRechazada)
def _carga_rechazada(request, exc):
    return _json(request, _ESTADO_CARGA.get(exc.codigo, 400), str(exc), codigo=exc.codigo)


@api.exception_handler(ValidationError)
def _invalido(request, exc):
    return _json(
        request,
        422,
        "Datos inválidos.",
        errores=exc.message_dict if hasattr(exc, "error_dict") else exc.messages,
    )


@api.exception_handler(cuentas.UltimoAdmin)
def _ultimo_admin(request, exc):
    return _json(request, 409, str(exc))


@api.exception_handler(servicios.Duplicado)
def _duplicado(request, exc):
    return _json(request, 409, str(exc))


@api.exception_handler(servicios.IntegridadRota)
def _integridad(request, exc):
    return _json(
        request, 409, "El archivo almacenado no coincide con su SHA-256.", codigo="integridad"
    )


# --- sesión ---------------------------------------------------------------------------------------
class LoginIn(Schema):
    username: str
    password: str
    codigo: str | None = None  # segundo factor, obligatorio si la cuenta lo tiene activo


@api.get("/auth/csrf", auth=None)
def obtener_csrf(request):
    """Entrega la cookie CSRF y el token: el cliente los reenvía en `X-CSRFToken` (login incluido)."""
    return {"csrf": get_token(request)}


def _verificar_csrf(request) -> bool:
    """El login no tiene sesión previa, pero también exige CSRF (evita iniciar sesión «por otro»)."""
    mw = CsrfViewMiddleware(lambda r: None)
    return mw.process_view(request, lambda r: None, (), {}) is None


@api.post("/auth/login", auth=None)
def iniciar_sesion(request, datos: LoginIn):
    if request.content_type != "application/json":  # estricto: nada de text/plain ni formularios
        return _json(request, 415, "El inicio de sesión exige Content-Type: application/json.")
    if not _verificar_csrf(request):
        return _json(request, 403, "Falta o es inválido el token CSRF.")
    if bloqueo.esta_bloqueado(datos.username):  # corta antes de `authenticate`: sin señal
        seguridad.registrar(seguridad.INGRESO_BLOQUEADO, request, estado=429)
        return _json(request, 429, "Cuenta bloqueada temporalmente por intentos fallidos.")
    usuario = authenticate(request, username=datos.username, password=datos.password)
    if usuario is None:
        return _json(request, 401, "Credenciales inválidas.")  # mismo texto exista o no la cuenta
    con_factor = totp.factor_activo(usuario) is not None
    if con_factor:
        if not datos.codigo:
            return _json(request, 401, "Falta el código del segundo factor.", segundo_factor=True)
        resultado = totp.comprobar(usuario, datos.codigo)
        if resultado == totp.BLOQUEADO:
            seguridad.registrar(seguridad.INGRESO_BLOQUEADO, request, estado=429)
            return _json(request, 429, "Cuenta bloqueada temporalmente por intentos fallidos.")
        if resultado != totp.OK:
            seguridad.registrar(seguridad.INGRESO_FALLIDO, request, estado=401)
            return _json(request, 401, "Código incorrecto.", segundo_factor=True)
    login(request, usuario)
    if con_factor:
        totp.marcar_sesion(request, usuario)
    return {"ok": True}


@api.post("/auth/logout")
def cerrar_sesion(request):
    logout(request)
    return {"ok": True}


# --- registro -------------------------------------------------------------------------------------
class EntregableIn(Schema):
    codigo: str
    titulo: str


def _documentos_abiertos() -> None:
    if not settings.REGISTRO_DOCUMENTOS_ABIERTO:
        raise Http404("Documentos cerrados")


def _entregable_out(e: Entregable, vigente: str | None) -> dict:
    return {"codigo": e.codigo, "titulo": e.titulo, "revision_vigente": vigente}


def _revision_out(r: Revision) -> dict:
    return {
        "correlativo": r.correlativo,
        "sha256": r.sha256,
        "tamano_bytes": r.fuente.tamano_bytes,
        "tipo": r.fuente.tipo_verificado,
        "nombre_original": r.nombre_original,
        "emitida_en": r.emitida_en.isoformat(),
    }


@api.get("/proyectos/{codigo}/entregables")
def listar_entregables(request, codigo: str):
    _documentos_abiertos()
    p = acceso.proyecto_de_miembro(request.user, codigo)
    acceso.exigir(request.user, p, "registro.ver")
    # correlativo vigente por subconsulta, con el orden de `Entregable.revision_vigente`
    ultima = Revision.objects.filter(entregable=OuterRef("pk")).order_by("-id")
    filas = Entregable.objects.filter(project=p).annotate(
        vigente=Subquery(ultima.values("correlativo")[:1])
    )
    return [_entregable_out(e, e.vigente) for e in filas]


@api.post("/proyectos/{codigo}/entregables", response={201: dict})
def crear_entregable(request, codigo: str, datos: EntregableIn):
    _documentos_abiertos()
    p = acceso.proyecto_de_miembro(request.user, codigo)
    e = servicios.crear_entregable(p, request.user, datos.codigo, datos.titulo)
    return Status(201, _entregable_out(e, None))  # recién creado: sin revisiones


def _entregable(user, codigo: str, ecodigo: str, accion: str) -> Entregable:
    """Membresía, permiso y búsqueda, en ese orden: sin permiso no se sabe si el entregable existe."""
    _documentos_abiertos()  # revisiones: listar, subir y descargar
    p = acceso.proyecto_de_miembro(user, codigo)
    acceso.exigir(user, p, accion)
    e = Entregable.objects.filter(project=p, codigo=ecodigo).first()
    if e is None:
        raise acceso.NoMiembro(ecodigo)
    return e


@api.get("/proyectos/{codigo}/entregables/{ecodigo}/revisiones")
def listar_revisiones(request, codigo: str, ecodigo: str):
    e = _entregable(request.user, codigo, ecodigo, "registro.ver")
    return [_revision_out(r) for r in e.revisiones.select_related("fuente")]


@api.post("/proyectos/{codigo}/entregables/{ecodigo}/revisiones", response={201: dict})
def subir_revision(
    request,
    codigo: str,
    ecodigo: str,
    correlativo: Form[str],
    archivo: File[UploadedFile],
):
    e = _entregable(request.user, codigo, ecodigo, "registro.subir_revision")
    r = servicios.subir_revision(e, request.user, correlativo, archivo)
    return Status(201, _revision_out(r))


@api.get("/proyectos/{codigo}/entregables/{ecodigo}/revisiones/{correlativo}/archivo")
def descargar(request, codigo: str, ecodigo: str, correlativo: str):
    e = _entregable(request.user, codigo, ecodigo, "registro.descargar")
    r = (
        Revision.objects.select_related("fuente")
        .filter(entregable=e, correlativo=correlativo)
        .first()
    )
    if r is None:
        return _json(request, 404, "Revisión no encontrada.")
    archivo, extension = servicios.abrir_para_descarga(r, request.user)
    # El nombre de descarga se arma con códigos ya validados; el nombre del cliente nunca se usa.
    nombre = re.sub(r"[^A-Za-z0-9._-]", "_", f"{e.codigo}_{r.correlativo}.{extension}")
    resp = FileResponse(
        archivo, as_attachment=True, filename=nombre, content_type="application/octet-stream"
    )
    resp["X-Content-Type-Options"] = "nosniff"
    resp["X-JEJ-SHA256"] = r.sha256
    return resp


# --- administración -------------------------------------------------------------------------------
class MembresiaIn(Schema):
    usuario: str
    rol: str


@api.get("/proyectos/{codigo}/membresias")
def listar_membresias(request, codigo: str):
    p = acceso.proyecto_de_miembro(request.user, codigo)
    acceso.exigir(request.user, p, "administracion.membresias")
    return [
        {"usuario": m.user.username, "rol": m.rol}
        for m in Membership.objects.filter(project=p)
        .select_related("user")
        .order_by("user__username")
    ]


@api.post("/proyectos/{codigo}/membresias")
def asignar_membresia(request, codigo: str, datos: MembresiaIn):
    p = acceso.proyecto_de_miembro(request.user, codigo)
    acceso.exigir(request.user, p, "administracion.membresias")
    if datos.rol not in roles.ROLES:
        return _json(request, 422, "Rol desconocido.")
    u = User.objects.filter(username=datos.usuario).first()
    if u is None:
        return _json(request, 404, "Usuario no encontrado.")  # no se crean cuentas aquí
    m, creada = cuentas.asignar(u, p, datos.rol, actor=request.user)
    return {"usuario": u.username, "rol": m.rol, "creada": creada}


@api.delete("/proyectos/{codigo}/membresias/{usuario}")
def revocar_membresia(request, codigo: str, usuario: str):
    p = acceso.proyecto_de_miembro(request.user, codigo)
    acceso.exigir(request.user, p, "administracion.membresias")
    u = User.objects.filter(username=usuario).first()
    try:
        if u is None:
            raise Membership.DoesNotExist
        abiertas = cuentas.revocar(u, p, actor=request.user)
    except Membership.DoesNotExist:
        return _json(request, 404, "Usuario no encontrado.")
    return {"usuario": u.username, "incidencias_abiertas": abiertas}
