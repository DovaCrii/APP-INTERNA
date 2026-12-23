"""API django-ninja v1 de seguimiento: incidencias, bandeja, notificaciones, cronograma, avance y cortes.

Códigos: 200/201 ok · 401 sin sesión · 403 miembro sin permiso para la acción · 404 no miembro o proyecto
inexistente (ADR 0043 D1), y el Mandante que pide una incidencia no compartida (o que no existe) ·
409 conflicto de versión o estado · 422 datos inválidos.
Las incidencias se devuelven como instancias de `issue/1` y los cortes como `progress-cut/1`.
"""

from __future__ import annotations

import datetime as dt

from accounts import acceso, roles
from accounts.models import Membership
from design.models import Line
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Exists, OuterRef, Q
from django.http import JsonResponse
from django.utils import timezone
from jej_kernel import bandeja as kbandeja
from jej_kernel import contratos
from jej_kernel import seguimiento as kernel
from ninja import NinjaAPI, Query, Schema, Status
from ninja.security import django_auth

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


@api.exception_handler(acceso.NoMiembro)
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


def _perfil(user, project) -> str:
    p = servicios.perfil(user, project)
    if p is None:
        raise acceso.SinPermiso("sin membresía")
    return p


def _incidencia_de_proyecto(user, codigo_proyecto: str, codigo: str) -> Incidencia:
    pr = acceso.proyecto_de_miembro(user, codigo_proyecto)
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


def _para_mandante(datos: dict) -> dict:
    """Vista del Mandante (ADR 0030). Si no se puede proyectar con seguridad, se responde 404 (falla cerrado)."""
    try:
        return kernel.proyectar_para_mandante(datos)
    except kernel.ProyeccionInvalida:
        raise NoEncontrada from None


def _detalle(inc: Incidencia, user) -> dict:
    datos = contrato.validar(inc)
    p = _perfil(user, inc.project)
    if p == "MA":
        return {
            "incidencia": _para_mandante(datos),
            "acciones": [],
            "modo_lectura": True,
            "ancla_obsoleta": None,
            "comentarios": [
                _comentario_out(c) for c in inc.comentarios.all() if c.visibilidad == "COMPARTIDO"
            ],
        }
    rel = kernel.relaciones_de(datos, f"U-{user.pk:04d}")
    acciones = []
    for a in kernel.ACCIONES:
        r = kernel.TRANSICIONES[a]
        if a == "CREAR" or inc.estado not in r.origenes:
            continue
        if r.visibilidad_origen and r.visibilidad_origen != inc.visibilidad:
            continue  # COMPARTIR solo se ofrece si es interna; DEJAR_DE_COMPARTIR solo si está compartida
        d = kernel.evaluar(inc.estado, a, p, rel, inc.visibilidad)
        acciones.append({"accion": a, "permitida": d.permitido, "motivo": d.motivo})
    return {
        "incidencia": datos,
        "acciones": acciones,
        "modo_lectura": False,
        "ancla_obsoleta": servicios.ancla_obsoleta(inc),
        "comentarios": [_comentario_out(c) for c in inc.comentarios.all()],
    }


def _comentario_out(c) -> dict:
    return {
        "autor": f"U-{c.autor_id:04d}",
        "texto": c.texto,
        "visibilidad": c.visibilidad,
        "creado_en": c.creado_en.isoformat(),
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
    pr = acceso.proyecto_de_miembro(request.user, codigo)
    p = _perfil(request.user, pr)
    qs = (
        Incidencia.objects.select_related("project", "line", "design_version", "autor")
        .prefetch_related("historial")
        .filter(project=pr)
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
    salida = [contrato.a_contrato(i) for i in qs.order_by("numero")]
    if p != "MA":
        return salida
    vistas = []
    for d in salida:
        try:
            vistas.append(kernel.proyectar_para_mandante(d))
        except kernel.ProyeccionInvalida:
            continue  # no se puede mostrar con seguridad: se omite
    return vistas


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
    pr = acceso.proyecto_de_miembro(request.user, codigo)
    _perfil(request.user, pr)
    linea = Line.objects.filter(project=pr, codigo=datos.linea).first()
    if linea is None:
        raise servicios.DatoInvalido(f"línea desconocida: {datos.linea}")
    # El responsable llega como id y lo resuelve el servicio DESPUÉS de comprobar el permiso.
    inc = servicios.crear_incidencia(
        pr, request.user, linea, datos.jej_id, datos.tipo, datos.titulo, datos.prioridad, datos.responsable,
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
    confirmar: bool = False  # COMPARTIR exige true (ADR 0030)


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
        payload["responsable"] = (
            datos.responsable
        )  # id sin resolver: lo resuelve el servicio tras el permiso
    if accion == "COMPARTIR":
        payload["confirmar"] = datos.confirmar
    if datos.cambiar_vence:
        payload["vence"] = datos.vence.isoformat() if datos.vence else None
    i = servicios.transicionar(i, request.user, accion, datos.version, payload)
    return _detalle(i, request.user)


class ComentarioIn(Schema):
    texto: str
    visible_mandante: bool = (
        False  # solo vale en incidencias compartidas; el Mandante siempre comparte
    )


@api.post("/proyectos/{codigo}/incidencias/{inc}/comentarios", response={201: dict})
def comentar(request, codigo: str, inc: str, datos: ComentarioIn):
    i = _incidencia_de_proyecto(request.user, codigo, inc)
    c = servicios.comentar(i, request.user, datos.texto, datos.visible_mandante)
    return Status(201, _comentario_out(c))


# --- bandeja y notificaciones --------------------------------------------------------------------
@api.get("/proyectos/{codigo}/bandeja")
def bandeja(
    request, codigo: str, tramo: str | None = None, desde: int = 0, limite: int | None = None
):
    """Bandeja del usuario. Los conteos son de TODA la bandeja; `filas` se pagina por tramo
    (`desde`, `limite`; `limite` no pasa de `BANDEJA_PAGINA_MAX`). Con `tramo` solo se devuelve ese tramo."""
    pr = acceso.proyecto_de_miembro(request.user, codigo)
    p = _perfil(request.user, pr)
    if p in ("MA", "AD"):
        raise acceso.SinPermiso("el rol no tiene bandeja")
    if desde < 0 or (limite is not None and limite < 1):
        raise servicios.DatoInvalido("desde y limite deben ser positivos")
    if tramo is not None and tramo not in kbandeja.TRAMOS:
        raise servicios.DatoInvalido(f"tramo desconocido: {tramo}")
    tope = settings.BANDEJA_PAGINA_MAX
    limite = min(limite or tope, tope)
    hoy = servicios.hoy_santiago()
    # Solo lo que podría estar en MI bandeja (responsable o por verificar); el resto no se carga.
    base = (
        Incidencia.objects.select_related("project", "line", "design_version")
        .prefetch_related("historial")
        .filter(project=pr)
        .filter(Q(responsable=request.user) | Q(estado="RESUELTA"))
    )
    mias = []
    for i in base:
        datos = contrato.a_contrato(i)
        rel = kernel.relaciones_de(datos, f"U-{request.user.pk:04d}")
        if i.estado == "RESUELTA":
            if kernel.evaluar("RESUELTA", "VERIFICAR_CERRAR", p, rel).permitido:
                mias.append(datos)
        elif i.responsable_id == request.user.pk:
            mias.append(datos)
    res = kbandeja.clasificar(mias, hoy)
    ids = {i["id"]: i for i in mias}
    for nombre, t in list(res["tramos"].items()):
        if tramo is not None and nombre != tramo:
            t["filas"] = []
            continue
        pagina = t["ids"][desde : desde + limite]
        t["filas"] = [
            {"id": x, "titulo": ids[x]["titulo"], "estado": ids[x]["estado"], "prioridad": ids[x]["prioridad"],
             "vence": kbandeja.texto_vencimiento(ids[x]["vence"], hoy)}
            for x in pagina
        ]  # fmt: skip
        t["desde"], t["limite"] = desde, limite
    return {"hoy": hoy.isoformat(), **res, "etiquetas": kbandeja.ETIQUETAS}


def _notif(n: Notificacion) -> dict:
    return {
        "id": n.pk, "tipo": n.tipo, "texto": n.texto, "creada_en": n.creada_en.isoformat(),
        "leida": n.leida_en is not None, "incidencia": n.incidencia.codigo if n.incidencia_id else None,
    }  # fmt: skip


def _notificaciones_visibles(user):
    """Solo notificaciones de proyectos donde el usuario SIGUE siendo miembro. Si hoy es Mandante, solo las
    de incidencias compartidas con él (una membresía cambiada no filtra lo que antes era interno)."""
    mem = Membership.objects.filter(user=user, project=OuterRef("project"))
    operativa = mem.exclude(rol=roles.CLIENTE_OBSERVADOR)
    return (
        Notificacion.objects.filter(destinatario=user)
        .annotate(es_miembro=Exists(mem), es_operativa=Exists(operativa))
        .filter(
            Q(es_operativa=True) | Q(es_miembro=True, incidencia__visibilidad="COMPARTIDA_MANDANTE")
        )
    )


@api.get("/notificaciones")
def notificaciones(request):
    qs = _notificaciones_visibles(request.user).select_related("incidencia")
    return {
        "sin_leer": qs.filter(leida_en__isnull=True).count(),
        "items": [_notif(n) for n in qs[:50]],
    }


@api.post("/notificaciones/{nid}/leer")
def leer(request, nid: int):
    visibles = _notificaciones_visibles(request.user).filter(pk=nid)
    if not visibles.exists():
        raise NoEncontrada
    filas = Notificacion.objects.filter(pk=nid, leida_en__isnull=True).update(
        leida_en=timezone.now()
    )
    return {"leidas": filas}


@api.post("/notificaciones/leer_todas")
def leer_todas(request):
    ids = list(
        _notificaciones_visibles(request.user)
        .filter(leida_en__isnull=True)
        .values_list("pk", flat=True)
    )
    return {"leidas": Notificacion.objects.filter(pk__in=ids).update(leida_en=timezone.now())}


# --- cronograma, avance y cortes (solo roles que operan; el Mandante recibe 403) -------------------
class CronogramaIn(Schema):
    nombre_original: str
    contenido: str


@api.post("/proyectos/{codigo}/cronogramas", response={201: dict})
def importar(request, codigo: str, datos: CronogramaIn):
    pr = acceso.proyecto_de_miembro(request.user, codigo)
    _perfil(request.user, pr)
    c = crono.importar_cronograma(pr, request.user, datos.contenido, datos.nombre_original)
    return Status(201, {"version": c.version, "sha256": c.sha256, "tareas": c.tareas.count()})


@api.get("/proyectos/{codigo}/cronogramas")
def listar_cronogramas(request, codigo: str):
    pr = acceso.proyecto_de_miembro(request.user, codigo)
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
    motivo: str = ""  # obligatorio si la fecha es <= el último corte emitido (ADR 0031)


@api.post("/proyectos/{codigo}/avance", response={201: dict})
def declarar(request, codigo: str, datos: AvanceIn):
    pr = acceso.proyecto_de_miembro(request.user, codigo)
    _perfil(request.user, pr)
    linea = Line.objects.filter(project=pr, codigo=datos.linea).first()
    if linea is None:
        raise servicios.DatoInvalido(f"línea desconocida: {datos.linea}")
    a = crono.declarar_avance(
        pr, request.user, linea, datos.jej_id, datos.completado, datos.fecha, motivo=datos.motivo
    )
    return Status(201, {"id": a.pk, "jej_id": a.jej_id, "completado": a.completado})


class VerificarIn(Schema):
    fecha: dt.date
    motivo: str = ""


@api.post("/proyectos/{codigo}/avance/{aid}/verificar")
def verificar(request, codigo: str, aid: int, datos: VerificarIn):
    pr = acceso.proyecto_de_miembro(request.user, codigo)
    _perfil(request.user, pr)
    a = (
        AvanceElemento.objects.filter(pk=aid, line__project=pr)
        .select_related("line__project")
        .first()
    )
    if a is None:
        raise NoEncontrada
    a = crono.verificar_avance(a, request.user, datos.fecha, motivo=datos.motivo)
    return {"id": a.pk, "verificado_por": f"U-{a.verificado_por_id:04d}"}


class AnularIn(Schema):
    motivo: str


@api.post("/proyectos/{codigo}/avance/{aid}/anular")
def anular(request, codigo: str, aid: int, datos: AnularIn):
    pr = acceso.proyecto_de_miembro(request.user, codigo)
    _perfil(request.user, pr)
    a = (
        AvanceElemento.objects.filter(pk=aid, line__project=pr)
        .select_related("line__project")
        .first()
    )
    if a is None:
        raise NoEncontrada
    an = crono.anular_avance(a, request.user, datos.motivo)
    return {"id": a.pk, "anulada_en": an.anulada_en.isoformat()}


def _contexto_corte(request, codigo: str, linea: str, version: int):
    pr = acceso.proyecto_de_miembro(request.user, codigo)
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
    pr = acceso.proyecto_de_miembro(request.user, codigo)
    acceso.exigir(request.user, pr, "seguimiento.ver_avance")
    return [
        {"linea": c.line.codigo, "fecha_corte": c.fecha_corte.isoformat(), "sha256": c.resultado_sha256, "estado": c.resultado["estado"]}
        for c in CorteAvance.objects.filter(project=pr).select_related("line")
    ]  # fmt: skip


@api.get("/proyectos/{codigo}/cortes/{linea}/{fecha}")
def ver_corte(request, codigo: str, linea: str, fecha: dt.date):
    pr = acceso.proyecto_de_miembro(request.user, codigo)
    acceso.exigir(request.user, pr, "seguimiento.ver_avance")
    c = CorteAvance.objects.filter(project=pr, line__codigo=linea, fecha_corte=fecha).first()
    if c is None:
        raise NoEncontrada
    return c.resultado
