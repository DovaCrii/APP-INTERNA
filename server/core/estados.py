"""Estados de la interfaz de gestión (ADR 0035): palabra del glosario + ícono Tabler, nunca solo color.

Las cinco palabras son las de la sección «Estados y datos» de `docs/ux/GLOSARIO_UI.md`. FIXTURE y todo lo no
verificado llevan la franja achurada (`.no-verificado`), con significado único en la plataforma.
"""

from __future__ import annotations

NIVELES = ("error", "advertencia", "correcto", "informacion", "fixture")

PALABRAS = {
    "error": "Error",
    "advertencia": "Advertencia",
    "correcto": "Correcto",
    "informacion": "Información",
    "fixture": "FIXTURE",
}
ICONOS = {
    "error": "octagono-error",
    "advertencia": "alert-triangle",
    "correcto": "circle-check",
    "informacion": "rombo-info",
    "fixture": "cuadro-rayado",
}


def contexto_estado(
    nivel: str,
    texto: str = "",
    detalle: str = "",
    no_verificado: bool | None = None,
    mono: bool = False,
) -> dict:
    """Contexto de `core/_estado.html`. `fixture` siempre es no verificado; para el resto se declara."""
    if nivel not in PALABRAS:
        raise ValueError(f"nivel de estado desconocido: {nivel!r}")
    return {
        "nivel": nivel,
        "palabra": PALABRAS[nivel],
        "icono": ICONOS[nivel],
        "texto": texto,
        "detalle": detalle,
        "no_verificado": True if nivel == "fixture" else bool(no_verificado),
        "mono": bool(mono),  # el detalle es un identificador o enum técnico: va en monoespaciada
    }
