"""Registro de esquemas JSON (draft 2020-12) y validación contra contracts/schemas."""

from __future__ import annotations

import json
import re
from functools import cache, lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator, validators
from jsonschema.exceptions import ValidationError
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


def _traducir_pattern(p: str) -> str:
    """Emula en `re` de Python el `$` de ECMA-262 (JSON Schema 2020-12).

    En ECMA-262, sin el flag `m`, `$` solo calza al final absoluto; en Python también antes de
    un `\\n` final. Se reemplaza por `\\Z` todo `$` fuera de una clase `[...]` y sin escapar.
    Los escapes `\\x` se copian tal cual; un `]` justo tras `[` o `[^` es literal.
    """
    out: list[str] = []
    i, n = 0, len(p)
    while i < n:
        c = p[i]
        if c == "\\":
            out.append(p[i : i + 2])
            i += 2
        elif c == "[":
            j = i + 1
            if j < n and p[j] == "^":
                j += 1
            if j < n and p[j] == "]":
                j += 1
            while j < n and p[j] != "]":
                j += 2 if p[j] == "\\" else 1
            out.append(p[i : j + 1])
            i = j + 1
        elif c == "$":
            out.append(r"\Z")
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


@cache
def _compilar(patron: str) -> re.Pattern[str]:
    return re.compile(_traducir_pattern(patron))


def _pattern_ecma(validador, patron, instancia, esquema):
    if validador.is_type(instancia, "string") and not _compilar(patron).search(instancia):
        yield ValidationError(f"{instancia!r} does not match {patron!r}")


# Draft 2020-12 con `pattern` de semántica ECMA-262 (ADR 0005, «Dialecto de expresiones regulares»).
_Validador = validators.extend(Draft202012Validator, {"pattern": _pattern_ecma})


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
    validador = _Validador(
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
    validador = _Validador(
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
