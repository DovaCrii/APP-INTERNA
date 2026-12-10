"""Datos con procedencia y fuente (ADR 0025). Sin fuente no hay dato; sin dato, NO_EVALUADO."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import asdict, dataclass

from jej_hidraulica.errores import (
    DatoSinFuente,
    ProcedenciaIncoherente,
    UnidadIncorrecta,
)

PROCEDENCIAS = ("FIXTURE", "INFORMADO_PERSONA", "REFERENCIA_PUBLICADA", "ENSAYO")


@dataclass(frozen=True)
class Dato:
    valor: float
    unidad: str
    procedencia: str
    fuente: str
    ruta: str = ""

    @property
    def es_fixture(self) -> bool:
        return self.procedencia == "FIXTURE"


@dataclass(frozen=True)
class Motivo:
    """Razón de un NO_EVALUADO o de una ADVERTENCIA."""

    codigo: str
    ref: str
    mensaje: str

    def a_dict(self) -> dict:
        return asdict(self)


def es_dato(obj) -> bool:
    return isinstance(obj, dict) and "valor" in obj and "unidad" in obj


def datos_de(obj, ruta: str = "") -> Iterator[tuple[str, dict]]:
    """Itera (ruta, dato) para todo dict con `valor` y `unidad`."""
    if es_dato(obj):
        yield ruta, obj
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from datos_de(v, f"{ruta}/{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from datos_de(v, f"{ruta}/{i}")


def verificar_datos(doc: dict, nombre: str = "") -> None:
    """DatoSinFuente si algún dato carece de fuente; ProcedenciaIncoherente si contradice es_fixture."""
    es_fx = bool(doc.get("es_fixture"))
    for ruta, d in datos_de(doc):
        ref = f"{nombre}{ruta}"
        fuente = d.get("fuente")
        if not isinstance(fuente, str) or not fuente.strip():
            raise DatoSinFuente(ref)
        proc = d.get("procedencia")
        if es_fx and proc != "FIXTURE":
            raise ProcedenciaIncoherente(
                ref, f"es_fixture=true exige procedencia FIXTURE, no {proc}"
            )
        if not es_fx and proc == "FIXTURE":
            raise ProcedenciaIncoherente(ref, "procedencia FIXTURE exige es_fixture=true")


def a_dato(obj: dict | None, unidad: str, ruta: str) -> Dato | None:
    """Convierte un dato del JSON. None si falta (el llamador emite NO_EVALUADO)."""
    if obj is None:
        return None
    if obj.get("unidad") != unidad:
        raise UnidadIncorrecta(ruta, unidad, str(obj.get("unidad")))
    fuente = obj.get("fuente")
    if not isinstance(fuente, str) or not fuente.strip():
        raise DatoSinFuente(ruta)
    return Dato(float(obj["valor"]), unidad, obj["procedencia"], fuente, ruta)
