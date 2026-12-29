"""Estados de la interfaz de gestión (ADR 0035): palabra del glosario + ícono Tabler o propio, nunca solo color.

Las palabras son las de la sección «Estados y datos» de `docs/ux/GLOSARIO_UI.md`. «sin dato» es un nivel propio y
neutro (encargo 27): no es información y nunca lleva franja. FIXTURE y todo lo no
verificado llevan la franja achurada (`.no-verificado`), con significado único en la plataforma.
"""

from __future__ import annotations

NIVELES = ("error", "advertencia", "correcto", "informacion", "fixture", "sin-dato")

PALABRAS = {
    "error": "Error",
    "advertencia": "Advertencia",
    "correcto": "Correcto",
    "informacion": "Información",
    "fixture": "FIXTURE",
    "sin-dato": "sin dato",
}
ICONOS = {
    "error": "octagono-error",
    "advertencia": "alert-triangle",
    "correcto": "circle-check",
    "informacion": "rombo-info",
    "fixture": "cuadro-rayado",
    "sin-dato": "circulo-sin-dato",
}


def contexto_estado(
    nivel: str,
    texto: str = "",
    detalle: str = "",
    no_verificado: bool | None = None,
    mono: bool = False,
    solo_texto: bool = False,
) -> dict:
    """Contexto de `core/_estado.html`. `fixture` siempre es no verificado y `sin-dato` nunca; el resto se declara."""
    if nivel not in PALABRAS:
        raise ValueError(f"nivel de estado desconocido: {nivel!r}")
    contexto = {
        "nivel": nivel,
        "palabra": PALABRAS[nivel],
        "icono": ICONOS[nivel],
        "texto": "" if texto == PALABRAS[nivel] else texto,  # no se repite la palabra
        "detalle": detalle,
        "no_verificado": True
        if nivel == "fixture"
        else nivel != "sin-dato" and bool(no_verificado),
        "mono": bool(mono),  # el detalle es un identificador o enum técnico: va en monoespaciada
    }
    if solo_texto and texto:  # el texto ocupa el lugar de la palabra; ícono y color se mantienen
        contexto.update(palabra=texto, texto="")
    return contexto
