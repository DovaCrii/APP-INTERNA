"""Consultas de seguimiento compartidas por la API y las pantallas (encargo 30, T1). Solo lee.

El filtro por perfil se aplica SIEMPRE desde aquí: el Mandante solo ve lo compartido (ADR 0030).
"""

from __future__ import annotations

from datetime import date

from accounts import roles
from accounts.models import Membership
from design.models import DesignVersion
from django.db.models import Exists, OuterRef, Q, QuerySet, Subquery
from jej_kernel import bandeja as kbandeja
from jej_kernel import comparar
from jej_kernel import seguimiento as kernel
from projects.models import ProjectParameters

from seguimiento import contrato, servicios
from seguimiento.models import ComentarioIncidencia, Incidencia


def a_id(persona: str) -> int:
    try:
        numero = int(persona.removeprefix("U-"))
    except ValueError:
        numero = None
    if numero is None or not -(2**63) <= numero < 2**63:  # entero de 64 bits de la clave
        raise servicios.DatoInvalido(f"id de persona inválido: {persona[:40]}")
    return numero


def incidencias_visibles(project, perfil: str) -> QuerySet:
    """Incidencias del proyecto que el perfil puede leer."""
    qs = Incidencia.objects.filter(project=project)
    if perfil == "MA":
        qs = qs.filter(visibilidad="COMPARTIDA_MANDANTE")
    return qs


def compartidas(project) -> QuerySet:
    """Lo compartido con el Mandante, con lo que la proyección necesita (sin consultas por fila)."""
    return (
        incidencias_visibles(project, "MA")
        .select_related("project", "line", "design_version")
        .prefetch_related("historial")
    )


def con_sin_respuesta(qs: QuerySet) -> QuerySet:
    """Anota `sin_respuesta`: el último comentario compartido es de alguien cuyo rol VIGENTE es Mandante."""
    ultimo = (
        ComentarioIncidencia.objects.filter(
            incidencia=OuterRef("pk"),
            visibilidad="COMPARTIDO",
            incidencia__visibilidad="COMPARTIDA_MANDANTE",
        )
        .order_by("-id")
        .values("autor_id")[:1]
    )
    mandante = Membership.objects.filter(
        project=OuterRef("project"), user_id=OuterRef("ultimo_autor"), rol=roles.CLIENTE_OBSERVADOR
    )
    return qs.annotate(ultimo_autor=Subquery(ultimo)).annotate(sin_respuesta=Exists(mandante))


#: opciones del filtro «Mandante» de la lista interna
FILTRO_MANDANTE = (
    ("compartidas", "Compartidas"),
    ("sin_respuesta", "Con comentario sin respuesta"),
)


def filtrar(
    qs: QuerySet,
    *,
    estado=None,
    prioridad=None,
    tipo=None,
    linea=None,
    responsable=None,
    q=None,
    mandante=None,
) -> QuerySet:
    """Filtros opcionales; un valor vacío no filtra. `responsable` es un id `U-nnnn`."""
    for campo, valor in (
        ("estado", estado),
        ("prioridad", prioridad),
        ("tipo", tipo),
        ("line__codigo", linea),
    ):
        if valor:
            qs = qs.filter(**{campo: valor})
    if responsable:
        qs = qs.filter(responsable_id=a_id(responsable))
    if q:
        qs = qs.filter(titulo__icontains=q)
    if mandante == "compartidas":
        qs = qs.filter(visibilidad="COMPARTIDA_MANDANTE")
    elif mandante == "sin_respuesta":
        qs = con_sin_respuesta(qs).filter(sin_respuesta=True)
    return qs


def acciones(datos: dict, perfil: str, persona: str) -> list[dict]:
    """Acciones ofrecidas en el estado actual, con su motivo cuando no se permiten.

    `datos` es la instancia `issue/1`; el Mandante no recibe ninguna.
    """
    if perfil == "MA":
        return []
    rel = kernel.relaciones_de(datos, persona)
    salida = []
    for a in kernel.ACCIONES:
        r = kernel.TRANSICIONES[a]
        if a == "CREAR" or datos["estado"] not in r.origenes:
            continue
        if r.visibilidad_origen and r.visibilidad_origen != datos["visibilidad"]:
            continue  # COMPARTIR solo se ofrece si es interna; DEJAR_DE_COMPARTIR solo si está compartida
        d = kernel.evaluar(datos["estado"], a, perfil, rel, datos["visibilidad"])
        salida.append({"accion": a, "permitida": d.permitido, "motivo": d.motivo})
    return salida


def avisos_ancla(project, incidencias) -> dict[int, dict]:
    """{pk: aviso} de las pendientes cuyo elemento cambió entre su versión de diseño y la vigente.

    Mismo resultado que `servicios.ancla_obsoleta`, pero C1 se calcula una sola vez por par de versiones y
    el número de consultas no depende de las filas. Nunca cambia la incidencia.
    """
    pendientes = [i for i in incidencias if i.estado in kbandeja.PENDIENTES]
    if not pendientes:
        return {}
    vigentes = {
        v.line_id: v for v in DesignVersion.objects.filter(line__project=project, estado="VIGENTE")
    }
    atrasadas = [
        i
        for i in pendientes
        if i.line_id in vigentes and vigentes[i.line_id].pk != i.design_version_id
    ]
    if not atrasadas:
        return {}
    par = ProjectParameters.objects.filter(project=project, estado="VIGENTE").first()
    tol = par.datos["parametros"].get("c1_tol_pos_mm") if par else None
    if not tol:
        sin = {"categoria": "NO_EVALUADO", "motivo": "sin tolerancia c1_tol_pos_mm vigente"}
        return {i.pk: dict(sin) for i in atrasadas}
    anclas = DesignVersion.objects.in_bulk({i.design_version_id for i in atrasadas})
    comparaciones: dict[tuple[int, int], dict] = {}
    avisos = {}
    for i in atrasadas:
        ancla, vigente = anclas[i.design_version_id], vigentes[i.line_id]
        clave = (ancla.pk, vigente.pk)
        if clave not in comparaciones:
            c1 = comparar.comparar_c1(
                ancla.route_model, vigente.route_model, tol["valor"], tol["fuente"],
                f"v{ancla.numero}", f"v{vigente.numero}",
            )  # fmt: skip
            comparaciones[clave] = {r["elemento_id"]: r["categoria"] for r in c1["resultados"]}
        categoria = comparaciones[clave].get(i.jej_id)
        if categoria and categoria != "SIN_CAMBIO":
            avisos[i.pk] = {
                "categoria": categoria,
                "version_ancla": ancla.numero,
                "version_vigente": vigente.numero,
            }
    return avisos


def bandeja(project, user, perfil: str, hoy: date) -> tuple[dict, dict]:
    """(clasificación de la bandeja de `user`, {id: issue/1}). Solo carga lo que podría ser suyo."""
    base = (
        Incidencia.objects.select_related("project", "line", "design_version")
        .prefetch_related("historial")
        .filter(project=project)
        .filter(Q(responsable=user) | Q(estado="RESUELTA"))
    )
    mias = []
    for i in base:
        datos = contrato.a_contrato(i)
        rel = kernel.relaciones_de(datos, f"U-{user.pk:04d}")
        if i.estado == "RESUELTA":
            if kernel.evaluar("RESUELTA", "VERIFICAR_CERRAR", perfil, rel).permitido:
                mias.append(datos)
        elif i.responsable_id == user.pk:
            mias.append(datos)
    res = kbandeja.clasificar(mias, hoy)
    return res, {i["id"]: i for i in mias}
