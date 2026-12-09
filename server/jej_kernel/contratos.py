"""Registro de esquemas JSON (draft 2020-12) y validación contra contracts/schemas."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

RAIZ = Path(__file__).resolve().parents[2]
DIR_ESQUEMAS = RAIZ / "contracts" / "schemas"
DIR_FIXTURES = RAIZ / "contracts" / "fixtures"


class ContratoInvalido(ValueError):
    """La instancia no cumple el esquema."""

    def __init__(self, nombre: str, errores: list[str]):
        super().__init__(f"{nombre}: " + "; ".join(errores[:5]))
        self.nombre = nombre
        self.errores = errores


@lru_cache(maxsize=1)
def _cargar() -> tuple[Registry, dict[str, dict]]:
    esquemas: dict[str, dict] = {}
    registro = Registry()
    for ruta in sorted(DIR_ESQUEMAS.glob("*.schema.json")):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        nombre = ruta.name.removesuffix(".schema.json")
        esquemas[nombre] = datos
        registro = registro.with_resource(datos["$id"], Resource.from_contents(datos))
    return registro, esquemas


def nombres() -> list[str]:
    return sorted(_cargar()[1])


def esquema(nombre: str) -> dict:
    return _cargar()[1][nombre]


def errores(nombre: str, instancia) -> list[str]:
    registro, esquemas = _cargar()
    validador = Draft202012Validator(
        esquemas[nombre], registry=registro, format_checker=Draft202012Validator.FORMAT_CHECKER
    )
    out = []
    for e in sorted(validador.iter_errors(instancia), key=lambda x: list(x.absolute_path)):
        ruta = "/".join(str(p) for p in e.absolute_path) or "(raíz)"
        out.append(f"{ruta}: {e.message}")
    return out


def errores_ref(ref: str, instancia) -> list[str]:
    """Valida contra una definición interna, p. ej. 'urn:jej:schema:changeset:1#/$defs/operacion'."""
    registro, _ = _cargar()
    validador = Draft202012Validator(
        {"$ref": ref}, registry=registro, format_checker=Draft202012Validator.FORMAT_CHECKER
    )
    return [
        f"{'/'.join(str(p) for p in e.absolute_path) or '(raíz)'}: {e.message}"
        for e in validador.iter_errors(instancia)
    ]


def validar(nombre: str, instancia) -> None:
    errs = errores(nombre, instancia)
    if errs:
        raise ContratoInvalido(nombre, errs)


def cargar_json(ruta: Path | str):
    return json.loads(Path(ruta).read_text(encoding="utf-8"))
