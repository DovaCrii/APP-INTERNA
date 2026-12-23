"""Consultas de seguimiento compartidas por la API y las pantallas (encargo 30, T1). Solo lee.

El filtro por perfil se aplica SIEMPRE desde aquí: el Mandante solo ve lo compartido (ADR 0030).
"""

from __future__ import annotations

from datetime import date

from django.db.models import Q, QuerySet
from jej_kernel import bandeja as kbandeja
from jej_kernel import seguimiento as kernel

from seguimiento import contrato, servicios
from seguimiento.models import Incidencia


def a_id(persona: str) -> int:
    try:
        return int(persona.removeprefix("U-"))
    except ValueError:
        raise servicios.DatoInvalido(f"id de persona inválido: {persona}") from None


def incidencias_visibles(project, perfil: str) -> QuerySet:
    """Incidencias del proyecto que el perfil puede leer."""
    qs = Incidencia.objects.filter(project=project)
    if perfil == "MA":
        qs = qs.filter(visibilidad="COMPARTIDA_MANDANTE")
    return qs


def filtrar(
    qs: QuerySet, *, estado=None, prioridad=None, tipo=None, linea=None, responsable=None, q=None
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
