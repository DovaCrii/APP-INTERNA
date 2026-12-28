"""Catálogo único de módulos de la gestión (ADR 0040 §4, encargo 28 S1): zona, orden, ruta y acción.

Una entrada es visible si y solo si su ruta resuelve y el rol la permite. **Primero se resuelve la ruta y después
se consulta la matriz**: `visor.ver` todavía no existe (ADR 0040 §7) y consultarla lanza `AccionDesconocida`.
Lo que no resuelve no aparece, sin «próximamente».
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from accounts import roles
from django.conf import settings
from django.urls import NoReverseMatch, reverse

PLATAFORMA = "plataforma"
SECCIONES = "secciones"

#: Nombre visible de cada `Membership.rol` (barra lateral e Inicio; maqueta D2). Tabla única.
ETIQUETA_ROL = {
    "ADMIN": "Administrador",
    "DIRECCION": "Dirección",
    "COORDINADOR": "Coordinador",
    "ESPECIALISTA": "Especialista",
    "MODELADOR": "Modelador",
    "TOPOGRAFO": "Topógrafo",
    "REVISOR": "Revisor",
    "CLIENTE_OBSERVADOR": "Mandante",
}


@dataclass(frozen=True)
class Modulo:
    clave: str
    zona: str
    orden: int
    etiqueta: str
    ruta: str | None  # None: la ficha aún no fija el nombre de la ruta, así que no aparece
    accion: str | None  # None: basta con estar en la zona (sesión o membresía)
    solo_internos: bool = False  # el Mandante no la ve aunque no haya acción en la matriz
    #: solo la ve el Mandante, y solo si hay clave para sus referencias (ADR 0040, enmienda 2026-12-24)
    solo_mandante: bool = False


CATALOGO = (
    Modulo("inicio", PLATAFORMA, 1, "Inicio", "portal:inicio", None),
    Modulo("resumen", SECCIONES, 1, "Resumen", "portal:resumen", None),
    Modulo("topografia", SECCIONES, 2, "Topografía", "topografia:lista", "topo.ver"),
    Modulo("seguimiento", SECCIONES, 3, "Seguimiento", "seg:incidencias", None, solo_internos=True),
    Modulo(
        "compartidas",
        SECCIONES,
        4,
        "Incidencias compartidas",
        "seg:compartidas",
        None,
        solo_mandante=True,
    ),
    Modulo("visor", SECCIONES, 5, "Visor 3D", "visor:visor", "visor.ver"),
    Modulo("personas", SECCIONES, 6, "Personas", "portal:personas", "administracion.membresias"),
)


def resolver_ruta(modulo: Modulo, codigo: str | None) -> str | None:
    if modulo.ruta is None:
        return None
    kwargs = {"codigo": codigo} if modulo.zona == SECCIONES else None
    try:
        return reverse(modulo.ruta, kwargs=kwargs)
    except NoReverseMatch:
        return None


def modulos_visibles(
    rol: str | None,
    codigo: str | None,
    *,
    resolver: Callable[[Modulo, str | None], str | None] = resolver_ruta,
) -> list[dict]:
    """Entradas visibles para `rol` (None: sin membresía), en orden de zona y de sección."""
    visibles = []
    for m in sorted(CATALOGO, key=lambda m: (m.zona != PLATAFORMA, m.orden)):
        url = resolver(m, codigo)
        if url is None:
            continue
        if m.zona == SECCIONES and rol is None:
            continue
        if m.solo_internos and rol == roles.CLIENTE_OBSERVADOR:
            continue
        if m.solo_mandante and (rol != roles.CLIENTE_OBSERVADOR or not settings.CLAVE_SEUDONIMO):
            continue
        if m.accion and not roles.puede(rol, m.accion):
            continue
        visibles.append({"clave": m.clave, "zona": m.zona, "etiqueta": m.etiqueta, "url": url})
    return visibles
