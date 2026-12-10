"""API django-ninja v1 de seguimiento: incidencias, bandeja, notificaciones, cronograma, avance y cortes.

Códigos: 200/201 ok · 401 sin sesión · 403 sin permiso (rol o no miembro) · 404 el Mandante pide una
incidencia que no le fue compartida (o no existe) · 409 conflicto de versión o estado · 422 datos inválidos.
Las incidencias se devuelven como instancias de `issue/1` y los cortes como `progress-cut/1`.
"""

from __future__ import annotations

import datetime as dt

from accounts import acceso
from accounts.models import User
from design.models import Line
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.utils import timezone
from jej_kernel import bandeja as kbandeja
from jej_kernel import contratos
from jej_kernel import seguimiento as kernel
from ninja import NinjaAPI, Query, Schema, Status
from ninja.security import django_auth
from projects.models import Project

from seguimiento import contrato, servicios
from seguimiento import cronograma as crono
from seguimiento.models import (
    AvanceElemento,
    CorteAvance,
    Cronograma,
    Incidencia,
    Notificacion,
)

api = NinjaAPI(
    title="APP-INTERNA seguimiento", version="1", auth=django_auth, urls_namespace="seguimiento"
)


def _json(status: int, detalle: str, **extra):
    return JsonResponse({"detalle": detalle, **extra}, status=status)


class NoEncontrada(Exception):
    pass


@api.exception_handler(acceso.SinPermiso)
def _h403(request, exc):
    return _json(403, "Sin permiso para esta acción.")


@api.exception_handler(NoEncontrada)
def _h404(request, exc):
    return _json(404, "No encontrada.")


@api.exception_handler(servicios.ConflictoVersion)
def _h409(request, exc):
    return _json(409, str(exc), codigo="CONFLICTO")


@api.exception_handler(servicios.TransicionNoPermitida)
def _htr(request, exc):
    st = {"PERMISO": 403, "ESTADO": 409, "TEXTO": 422}[exc.causa]
    return _json(st, str(exc), codigo=exc.causa)


@api.exception_handler(servicios.ErrorDeSeguimiento)
def _hdato(request, exc):
    if isinstance(exc, crono.CronogramaRechazado):
        return _json(422, str(exc), errores=exc.errores)
    st = 409 if isinstance(exc, crono.Duplicado | crono.CorteNoEmitible) else 422
    return _json(st, str(exc))


@api.exception_handler(ValidationError)
def _hval(request, exc):
    return _json(422, "Datos inválidos.", errores=exc.messages)


@api.exception_handler(contratos.ContratoInvalido)
def _hcontrato(request, exc):
    return _json(422, str(exc), errores=exc.errores)


def _proyecto(codigo: str) -> Project:
    p = Project.objects.filter(codigo=codigo).first()
    if p is None:
        raise acceso.SinPermiso("proyecto desconocido")
    return p


def _perfil(user, project) -> str:
    p = servicios.perfil(user, project)
    if p is None:
        raise acceso.SinPermiso("sin membresía")
    return p


def _incidencia(user, codigo: str) -> Incidencia:
    """Resuelve INC-nnnnnn de los proyectos del usuario. El Mandante solo alcanza lo compartido (si no, 404)."""
    try:
        numero = int(codigo.removeprefix("INC-"))
    except ValueError:
        raise NoEncontrada from None
    cand = (
        Incidencia.objects.select_related("project", "line", "design_version")
        .filter(numero=numero, project__membresias__user=user)
        .distinct()
    )
    n = cand.count()
    if n == 0:
        raise NoEncontrada
    if n > 1:
        raise NoEncontrada  # ambiguo entre proyectos: se exige la ruta con proyecto (ver rutas de proyecto)
    inc = cand.get()
    p = _perfil(user, inc.project)
    if p == "MA" and inc.visibilidad != "COMPARTIDA_MANDANTE":
        raise NoEncontrada
    return inc


def _incidencia_de_proyecto(user, codigo_proyecto: str, codigo: str) -> Incidencia:
    pr = _proyecto(codigo_proyecto)
    p = _perfil(user, pr)
    try:
        numero = int(codigo.removeprefix("INC-"))
    except ValueError:
        raise NoEncontrada from None
    inc = (
        Incidencia.objects.select_related("project", "line", "design_version")
        .filter(project=pr, numero=numero)
        .first()
    )
    if inc is None or (p == "MA" and inc.visibilidad != "COMPARTIDA_MANDANTE"):
        raise NoEncontrada
    return inc


def _detalle(inc: Incidencia, user) -> dict:
    datos = contrato.validar(inc)
    p = _perfil(user, inc.project)
    rel = kernel.relaciones_de(datos, f"U-{user.pk:04d}")
    acciones = []
    for a in kernel.ACCIONES:
        if a == "CREAR":
            continue
        d = kernel.evaluar(inc.estado, a, p, rel)
        if inc.estado in kernel.TRANSICIONES[a].origenes:  # solo las que existen en este estado
            acciones.append({"accion": a, "permitida": d.permitido, "motivo": d.motivo})
    return {
        "incidencia": datos,
        "acciones": acciones if p != "MA" else [],
        "modo_lectura": p == "MA",
        "ancla_obsoleta": servicios.ancla_obsoleta(inc),
        "comentarios": [
            {"autor": f"U-{c.autor_id:04d}", "texto": c.texto, "creado_en": c.creado_en.isoformat()}
            for c in inc.comentarios.all()
        ],
    }


# --- incidencias --------------------------------------------------------------------------------
class FiltrosIn(Schema):
    estado: str | None = None
    responsable: str | None = None
    prioridad: str | None = None
    tipo: str | None = None
    linea: str | None = None
    q: str | None = None


@api.get("/proyectos/{codigo}/incidencias")
def listar_incidencias(request, codigo: str, f: Query[FiltrosIn]):
    pr = _proyecto(codigo)
    p = _perfil(request.user, pr)
    qs = Incidencia.objects.select_related("project", "line", "design_version", "autor").filter(
        project=pr
    )
    if p == "MA":
        qs = qs.filter(visibilidad="COMPARTIDA_MANDANTE")
    for campo, valor in (
        ("estado", f.estado),
        ("prioridad", f.prioridad),
        ("tipo", f.tipo),
        ("line__codigo", f.linea),
    ):
        if valor:
            qs = qs.filter(**{campo: valor})
    if f.responsable:
        qs = qs.filter(responsable_id=_a_id(f.responsable))
    if f.q:
        qs = qs.filter(titulo__icontains=f.q)
    return [contrato.a_contrato(i) for i in qs.order_by("numero")]


def _a_id(persona: str) -> int:
    try:
        return int(persona.removeprefix("U-"))
    except ValueError:
        raise servicios.DatoInvalido(f"id de persona inválido: {persona}") from None


class IncidenciaIn(Schema):
    linea: str
    jej_id: str
    tipo: str
    titulo: str
    prioridad: str
    responsable: str
    descripcion: str = ""
    vence: dt.date | None = None
    punto: dict | None = None
    camara: dict | None = None


@api.post("/proyectos/{codigo}/incidencias", response={201: dict})
def crear_incidencia(request, codigo: str, datos: IncidenciaIn):
    pr = _proyecto(codigo)
    _perfil(request.user, pr)
    linea = Line.objects.filter(project=pr, codigo=datos.linea).first()
    if linea is None:
        raise servicios.DatoInvalido(f"línea desconocida: {datos.linea}")
    resp = User.objects.filter(pk=_a_id(datos.responsable)).first()
    if resp is None:
        raise servicios.DatoInvalido("responsable desconocido")
    inc = servicios.crear_incidencia(
        pr, request.user, linea, datos.jej_id, datos.tipo, datos.titulo, datos.prioridad, resp,
        descripcion=datos.descripcion, vence=datos.vence, punto=datos.punto, camara=datos.camara,
    )  # fmt: skip
    return Status(201, _detalle(inc, request.user))


@api.get("/proyectos/{codigo}/incidencias/{inc}")
def ver_incidencia(request, codigo: str, inc: str):
    return _detalle(_incidencia_de_proyecto(request.user, codigo, inc), request.user)


class AccionIn(Schema):
    version: int
    resolucion: str | None = None
    motivo: str | None = None
    responsable: str | None = None
    vence: dt.date | None = None
    cambiar_vence: bool = False


@api.post("/proyectos/{codigo}/incidencias/{inc}/acciones/{accion}")
def accion_incidencia(request, codigo: str, inc: str, accion: str, datos: AccionIn):
    i = _incidencia_de_proyecto(request.user, codigo, inc)
    if accion not in kernel.TRANSICIONES or accion == "CREAR":
        raise NoEncontrada
    payload: dict = {}
    if datos.resolucion is not None:
        payload["resolucion"] = datos.resolucion
    if datos.motivo is not None:
        payload["motivo"] = datos.motivo
    if datos.responsable is not None:
        nuevo = User.objects.filter(pk=_a_id(datos.responsable)).first()
        if nuevo is None:
            raise servicios.DatoInvalido("responsable desconocido")
        payload["responsable"] = nuevo
    if datos.cambiar_vence:
        payload["vence"] = datos.vence.isoformat() if datos.vence else None
    i = servicios.transicionar(i, request.user, accion, datos.version, payload)
    return _detalle(i, request.user)


class ComentarioIn(Schema):
    texto: str


@api.post("/proyectos/{codigo}/incidencias/{inc}/comentarios", response={201: dict})
def comentar(request, codigo: str, inc: str, datos: ComentarioIn):
    i = _incidencia_de_proyecto(request.user, codigo, inc)
    c = servicios.comentar(i, request.user, datos.texto)
    return Status(
        201,
        {
            "autor": f"U-{c.autor_id:04d}",
            "texto": c.texto,
            "creado_en": c.creado_en.isoformat(),
        },
    )


# --- bandeja y notificaciones --------------------------------------------------------------------
@api.get("/proyectos/{codigo}/bandeja")
def bandeja(request, codigo: str):
    pr = _proyecto(codigo)
    p = _perfil(request.user, pr)
    if p in ("MA", "AD"):
        raise acceso.SinPermiso("el rol no tiene bandeja")
    hoy = servicios.hoy_santiago()
    mias = []
    for i in Incidencia.objects.select_related("project", "line", "design_version").filter(
        project=pr
    ):
        datos = contrato.a_contrato(i)
        rel = kernel.relaciones_de(datos, f"U-{request.user.pk:04d}")
        if i.estado == "RESUELTA":
            if kernel.evaluar("RESUELTA", "VERIFICAR_CERRAR", p, rel).permitido:
                mias.append(datos)
        elif i.responsable_id == request.user.pk:
            mias.append(datos)
    res = kbandeja.clasificar(mias, hoy)
    ids = {i["id"]: i for i in mias}
    for t in res["tramos"].values():
        t["filas"] = [
            {"id": x, "titulo": ids[x]["titulo"], "estado": ids[x]["estado"], "prioridad": ids[x]["prioridad"],
             "vence": kbandeja.texto_vencimiento(ids[x]["vence"], hoy)}
            for x in t["ids"]
        ]  # fmt: skip
    return {"hoy": hoy.isoformat(), **res, "etiquetas": kbandeja.ETIQUETAS}


def _notif(n: Notificacion) -> dict:
    return {
        "id": n.pk, "tipo": n.tipo, "texto": n.texto, "creada_en": n.creada_en.isoformat(),
        "leida": n.leida_en is not None, "incidencia": n.incidencia.codigo if n.incidencia_id else None,
    }  # fmt: skip


@api.get("/notificaciones")
def notificaciones(request):
    qs = Notificacion.objects.filter(destinatario=request.user).select_related("incidencia")
    return {
        "sin_leer": qs.filter(leida_en__isnull=True).count(),
        "items": [_notif(n) for n in qs[:50]],
    }


@api.post("/notificaciones/{nid}/leer")
def leer(request, nid: int):
    filas = Notificacion.objects.filter(
        pk=nid, destinatario=request.user, leida_en__isnull=True
    ).update(leida_en=timezone.now())
    if not Notificacion.objects.filter(pk=nid, destinatario=request.user).exists():
        raise NoEncontrada
    return {"leidas": filas}


@api.post("/notificaciones/leer_todas")
def leer_todas(request):
    return {
        "leidas": Notificacion.objects.filter(
            destinatario=request.user, leida_en__isnull=True
        ).update(leida_en=timezone.now())
    }


# --- cronograma, avance y cortes (solo roles que operan; el Mandante recibe 403) -------------------
class CronogramaIn(Schema):
    nombre_original: str
    contenido: str


@api.post("/proyectos/{codigo}/cronogramas", response={201: dict})
def importar(request, codigo: str, datos: CronogramaIn):
    pr = _proyecto(codigo)
    _perfil(request.user, pr)
    c = crono.importar_cronograma(pr, request.user, datos.contenido, datos.nombre_original)
    return Status(201, {"version": c.version, "sha256": c.sha256, "tareas": c.tareas.count()})


@api.get("/proyectos/{codigo}/cronogramas")
def listar_cronogramas(request, codigo: str):
    pr = _proyecto(codigo)
    acceso.exigir(request.user, pr, "seguimiento.ver_avance")
    return [
        {"version": c.version, "sha256": c.sha256, "nombre_original": c.nombre_original}
        for c in Cronograma.objects.filter(project=pr).order_by("version")
    ]


class AvanceIn(Schema):
    linea: str
    jej_id: str
    completado: bool
    fecha: dt.date


@api.post("/proyectos/{codigo}/avance", response={201: dict})
def declarar(request, codigo: str, datos: AvanceIn):
    pr = _proyecto(codigo)
    _perfil(request.user, pr)
    linea = Line.objects.filter(project=pr, codigo=datos.linea).first()
    if linea is None:
        raise servicios.DatoInvalido(f"línea desconocida: {datos.linea}")
    a = crono.declarar_avance(pr, request.user, linea, datos.jej_id, datos.completado, datos.fecha)
    return Status(201, {"id": a.pk, "jej_id": a.jej_id, "completado": a.completado})


class VerificarIn(Schema):
    fecha: dt.date


@api.post("/proyectos/{codigo}/avance/{aid}/verificar")
def verificar(request, codigo: str, aid: int, datos: VerificarIn):
    pr = _proyecto(codigo)
    _perfil(request.user, pr)
    a = (
        AvanceElemento.objects.filter(pk=aid, line__project=pr)
        .select_related("line__project")
        .first()
    )
    if a is None:
        raise NoEncontrada
    a = crono.verificar_avance(a, request.user, datos.fecha)
    return {"id": a.pk, "verificado_por": f"U-{a.verificado_por_id:04d}"}


def _contexto_corte(request, codigo: str, linea: str, version: int):
    pr = _proyecto(codigo)
    _perfil(request.user, pr)
    ln = Line.objects.filter(project=pr, codigo=linea).first()
    cr = Cronograma.objects.filter(project=pr, version=version).first()
    if ln is None or cr is None:
        raise servicios.DatoInvalido("línea o cronograma desconocidos")
    return pr, ln, cr


class CorteIn(Schema):
    linea: str
    cronograma_version: int
    fecha_corte: dt.date


@api.post("/proyectos/{codigo}/cortes", response={201: dict})
def emitir(request, codigo: str, datos: CorteIn):
    pr, ln, cr = _contexto_corte(request, codigo, datos.linea, datos.cronograma_version)
    c = crono.emitir_corte(pr, request.user, ln, cr, datos.fecha_corte)
    return Status(201, c.resultado)


@api.get("/proyectos/{codigo}/cortes/vista-previa")
def previa(request, codigo: str, linea: str, cronograma_version: int, fecha_corte: dt.date):
    pr, ln, cr = _contexto_corte(request, codigo, linea, cronograma_version)
    return crono.vista_previa(pr, request.user, ln, cr, fecha_corte)


@api.get("/proyectos/{codigo}/cortes")
def listar_cortes(request, codigo: str):
    pr = _proyecto(codigo)
    acceso.exigir(request.user, pr, "seguimiento.ver_avance")
    return [
        {"linea": c.line.codigo, "fecha_corte": c.fecha_corte.isoformat(), "sha256": c.resultado_sha256, "estado": c.resultado["estado"]}
        for c in CorteAvance.objects.filter(project=pr).select_related("line")
    ]  # fmt: skip


@api.get("/proyectos/{codigo}/cortes/{linea}/{fecha}")
def ver_corte(request, codigo: str, linea: str, fecha: dt.date):
    pr = _proyecto(codigo)
    acceso.exigir(request.user, pr, "seguimiento.ver_avance")
    c = CorteAvance.objects.filter(project=pr, line__codigo=linea, fecha_corte=fecha).first()
    if c is None:
        raise NoEncontrada
    return c.resultado
