"""Lecturas de Inicio y Resumen (encargo 31). Solo lee; el número de consultas no depende de las filas."""

from __future__ import annotations

from typing import TYPE_CHECKING

from accounts import roles
from accounts.models import Membership
from core import formato
from core.modulos import ETIQUETA_ROL
from visor import consultas as visor

# Topografía se importa dentro de cada función: SOFOS Viewer no la instala (ADR 0054).
if TYPE_CHECKING:
    from topografia.models import MarcoLevantamiento

#: máximo de levantamientos recientes (FIXTURE: valor de interfaz, no de ingeniería)
MAX_RECIENTES = 6
ETIQUETA_ESTADO_PROYECTO = {"ACTIVO": "Activo", "CERRADO": "Cerrado"}


def proyectos_de(usuario) -> list[dict]:
    """Proyectos de la persona (por membresía): activos primero y luego por código."""
    membresias = Membership.objects.filter(user=usuario).select_related("project")
    return [
        {
            "pk": m.project.pk,
            "codigo": m.project.codigo,
            "nombre": m.project.nombre,
            "rol": m.rol,
            "rol_etiqueta": ETIQUETA_ROL.get(m.rol, m.rol),
            "estado": ETIQUETA_ESTADO_PROYECTO.get(m.project.estado, m.project.estado),
        }
        for m in sorted(membresias, key=lambda m: (m.project.estado != "ACTIVO", m.project.codigo))
    ]


def con_topografia(proyectos: list[dict]) -> list[int]:
    """Identificadores de los proyectos cuyo rol puede ver la topografía."""
    return [p["pk"] for p in proyectos if roles.puede(p["rol"], "topo.ver")]


def con_visor(proyectos: list[dict]) -> list[int]:
    """Identificadores de los proyectos cuyo rol puede ver Archivos 3D."""
    return [p["pk"] for p in proyectos if roles.puede(p["rol"], "visor.ver")]


def archivos_recientes(
    ids_proyecto: list[int], limite: int = MAX_RECIENTES, usuario=None
) -> list[dict]:
    return visor.publicados_recientemente(ids_proyecto, limite, usuario)


def _marcos_vigentes(ids: list[int]) -> dict[int, MarcoLevantamiento]:
    vigentes: dict[int, MarcoLevantamiento] = {}
    if not ids:
        return vigentes
    from topografia.models import MarcoLevantamiento

    marcos = (
        MarcoLevantamiento.objects.filter(levantamiento_id__in=ids)
        .select_related("vinculo", "vinculo__marco_destino")
        .order_by("levantamiento_id", "-version")
    )
    for m in marcos:
        vigentes.setdefault(m.levantamiento_id, m)
    return vigentes


def levantamientos_recientes(ids_proyecto: list[int], limite: int = MAX_RECIENTES) -> list[dict]:
    """Levantamientos no archivados de esos proyectos, del más nuevo al más antiguo, con su marco vigente."""
    if not ids_proyecto:
        return []
    from topografia import presentacion
    from topografia.models import Levantamiento

    levs = list(
        Levantamiento.objects.filter(project_id__in=ids_proyecto, archivado=False)
        .select_related("project")
        .order_by("-creado_en", "-pk")[:limite]
    )
    marcos = _marcos_vigentes([x.pk for x in levs])
    return [
        {
            "lev": lev,
            "marco": marcos.get(lev.pk),
            "codigo": str(lev),
            "tipo": presentacion.ETIQUETA_TIPO.get(lev.tipo, lev.tipo),
            "georref": presentacion.georref_corto(marcos.get(lev.pk)),
            "control": presentacion.control_corto(presentacion.puntos_control(marcos.get(lev.pk))),
            "registro": formato.fecha_hora_cl(lev.creado_en),
        }
        for lev in levs
    ]


def ultimo(recientes: list[dict]) -> dict | None:
    """Cadena de etapas y plano del levantamiento más nuevo de la lista (una consulta: sus derivados)."""
    if not recientes:
        return None
    from topografia import plano_svg, presentacion

    fila = recientes[0]
    lev, marco = fila["lev"], fila["marco"]
    puntos = presentacion.puntos_control(marco)
    plano = plano_svg.plano(str(lev), puntos)
    # con vínculo las coordenadas son las del marco de destino; el estado sigue siendo el del levantamiento
    linea = presentacion.linea_marco(lev, marco, marco.vinculo.marco_destino) if plano else None
    return {
        "fila": fila,
        "etapas": presentacion.etapas_cadena(lev, marco, puntos, list(lev.derivados.all())),
        "plano": plano,
        "sin_coordenadas": puntos is not None and plano is None,
        "linea": linea,
    }
