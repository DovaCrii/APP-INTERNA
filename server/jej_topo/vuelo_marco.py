"""Compatibilidad de un vuelo AeroGeo candidato con el marco de un levantamiento (ADR 0045 V4, ADR 0032 R4).

Python puro. Decide SOLO por igualdad declarada de EPSG horizontal y vertical: no transforma, no reproyecta, no valida
EPSG y no sube el estado del candidato (que sigue `PENDIENTE_DECLARAR`). Sin igualdad demostrada no hay coordenadas
absolutas en la plataforma.

Entradas: un documento `jej.aerogeo-flight/1` y un `jej.survey-frame/1` (diccionarios). No se modifican.
"""

from __future__ import annotations

from typing import NamedTuple

COMPATIBLE = "COMPATIBLE"
INCOMPATIBLE = "INCOMPATIBLE"
NO_VERIFICABLE = "NO_VERIFICABLE"


class Compatibilidad(NamedTuple):
    resultado: str
    motivos: tuple[str, ...]


def _epsg(obj: object, *claves: str) -> int | None:
    for c in claves:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(c)
    return obj if isinstance(obj, int) and not isinstance(obj, bool) else None


def evaluar(candidato: dict, survey_frame: dict) -> Compatibilidad:
    """Resultado y motivos. `INCOMPATIBLE` si algún EPSG conocido de ambos lados difiere; `COMPATIBLE` solo si el
    horizontal y el vertical son conocidos de ambos lados e iguales; en cualquier otro caso `NO_VERIFICABLE`."""
    if candidato.get("estado_entrega") != "CON_ENTREGA_PROYECTADA":
        return Compatibilidad(
            NO_VERIFICABLE,
            ("el vuelo no trae entrega proyectada: no hay EPSG horizontal declarado",),
        )
    h_vuelo = _epsg(candidato, "referencia", "entrega_proyectada", "epsg")
    v_vuelo = _epsg(candidato, "referencia", "entrega_proyectada", "crs_vertical", "epsg")
    h_marco = _epsg(survey_frame, "crs_horizontal", "epsg")
    v_marco = _epsg(survey_frame, "crs_vertical", "epsg")
    motivos: list[str] = []
    if h_vuelo is not None and h_marco is not None and h_vuelo != h_marco:
        motivos.append("el EPSG horizontal del vuelo difiere del del marco")
    if v_vuelo is not None and v_marco is not None and v_vuelo != v_marco:
        motivos.append("el EPSG vertical del vuelo difiere del del marco")
    if motivos:
        return Compatibilidad(INCOMPATIBLE, tuple(motivos))
    if h_vuelo is None or h_marco is None:
        motivos.append("falta el EPSG horizontal declarado en el vuelo o en el marco")
    if v_vuelo is None or v_marco is None:
        motivos.append("falta el EPSG vertical declarado en el vuelo o en el marco")
    if motivos:
        return Compatibilidad(NO_VERIFICABLE, tuple(motivos))
    return Compatibilidad(COMPATIBLE, ("EPSG horizontal y vertical declarados e iguales",))


def compatibilidad(candidato: dict, survey_frame: dict) -> str:
    """`COMPATIBLE`, `INCOMPATIBLE` o `NO_VERIFICABLE` (ver `evaluar`)."""
    return evaluar(candidato, survey_frame).resultado
