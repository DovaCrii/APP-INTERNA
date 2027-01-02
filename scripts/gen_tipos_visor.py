"""Genera los tipos del visor desde `contracts/schemas` (encargo 60): `manifiesto.gen.ts` (viewer-package-1) y
`nota.gen.ts` (viewer-note-1).

Sin dependencias de npm: traduce solo las construcciones que usa ese esquema (y los `$defs` que referencia).
Una construcción que no sabe traducir es un error, nunca se omite en silencio. Las condiciones `allOf`/`if`
de la raíz no caben en un tipo y quedan listadas en la cabecera como «no expresadas».

Uso: `pixi run gen-tipos-visor`. No toca `contracts/`.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ESQUEMAS = RAIZ / "contracts" / "schemas"
ENTRADA = ESQUEMAS / "viewer-package-1.schema.json"
SALIDA = RAIZ / "web-viewer" / "src" / "visor-datos" / "manifiesto.gen.ts"
NOMBRE = "ManifiestoPaquete"
ENTRADA_NOTA = ESQUEMAS / "viewer-note-1.schema.json"
SALIDA_NOTA = RAIZ / "web-viewer" / "src" / "visor-datos" / "nota.gen.ts"
NOMBRE_NOTA = "NotaVisor"

#: Palabras que no cambian el tipo: anotaciones y restricciones de valor que TypeScript no expresa.
SIN_EFECTO = frozenset(
    "$schema $id $comment title description pattern minLength maxLength minimum maximum "
    "exclusiveMinimum exclusiveMaximum uniqueItems".split()
)
CON_EFECTO = frozenset(
    "type const enum properties required additionalProperties items minItems maxItems".split()
)
BASICOS = {"string": "string", "number": "number", "integer": "number", "boolean": "boolean",
           "null": "null"}  # fmt: skip


class NoSoportado(ValueError):
    pass


def leer_esquema(identificador: str) -> dict:
    """El esquema de `contracts/schemas` con ese `$id`."""
    for ruta in sorted(ESQUEMAS.glob("*.schema.json")):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        if datos.get("$id") == identificador:
            return datos
    raise NoSoportado(f"no hay un esquema con $id {identificador!r}")


def _resolver(nodo: dict, buscar: Callable[[str], dict]) -> dict:
    """Sigue `$ref`; lo escrito junto a la referencia se impone sobre lo referido."""
    while "$ref" in nodo:
        base, _, puntero = nodo["$ref"].partition("#/")
        if not base or not puntero:
            raise NoSoportado(f"$ref no soportada: {nodo['$ref']}")
        destino = buscar(base)
        for tramo in puntero.split("/"):
            destino = destino[tramo]
        nodo = {**destino, **{k: v for k, v in nodo.items() if k != "$ref"}}
    return nodo


def _literal(valor) -> str:
    if valor is not None and not isinstance(valor, str | int | float | bool):
        raise NoSoportado(f"const o enum no soportado: {valor!r}")
    return json.dumps(valor, ensure_ascii=False)


def _clave(nombre: str) -> str:
    return nombre if nombre.isidentifier() else json.dumps(nombre)


def _tipo(nodo, buscar, donde: str, sangria: str) -> str:
    if not isinstance(nodo, dict):
        raise NoSoportado(f"{donde}: esquema no soportado: {nodo!r}")
    nodo = _resolver(nodo, buscar)
    if ajenas := sorted(set(nodo) - SIN_EFECTO - CON_EFECTO):
        raise NoSoportado(f"{donde}: construcción no soportada: {', '.join(ajenas)}")
    if "const" in nodo:
        return _literal(nodo["const"])
    if "enum" in nodo:
        return " | ".join(_literal(v) for v in nodo["enum"])
    tipos = nodo.get("type")
    if tipos is None:
        raise NoSoportado(f"{donde}: sin type, const ni enum")
    partes = []
    for t in tipos if isinstance(tipos, list) else [tipos]:
        if t in BASICOS:
            partes.append(BASICOS[t])
        elif t == "array":
            partes.append(_arreglo(nodo, buscar, donde, sangria))
        elif t == "object":
            partes.append(_objeto(nodo, buscar, donde, sangria))
        else:
            raise NoSoportado(f"{donde}: type no soportado: {t!r}")
    return " | ".join(dict.fromkeys(partes))


def _arreglo(nodo, buscar, donde: str, sangria: str) -> str:
    if "items" not in nodo:
        raise NoSoportado(f"{donde}: arreglo sin items")
    item = _tipo(nodo["items"], buscar, f"{donde}[]", sangria)
    largo = nodo.get("minItems")
    if largo and largo == nodo.get("maxItems"):
        return f"[{', '.join([item] * largo)}]"
    return f"({item})[]" if " | " in item else f"{item}[]"


def _objeto(nodo, buscar, donde: str, sangria: str) -> str:
    if nodo.get("additionalProperties") is not False or "properties" not in nodo:
        raise NoSoportado(f"{donde}: solo objetos cerrados (additionalProperties: false)")
    propiedades, exigidas = nodo["properties"], set(nodo.get("required", []))
    if sobran := sorted(exigidas - set(propiedades)):
        raise NoSoportado(f"{donde}: required sin propiedad: {', '.join(sobran)}")
    dentro = sangria + "  "
    lineas = [
        f"{dentro}{_clave(n)}{'' if n in exigidas else '?'}: "
        f"{_tipo(v, buscar, f'{donde}.{n}', dentro)};"
        for n, v in propiedades.items()
    ]
    return "{\n" + "\n".join(lineas) + f"\n{sangria}}}"


def _no_expresadas(esquema: dict) -> list[str]:
    condiciones = [(f"allOf[{i}]", c) for i, c in enumerate(esquema.get("allOf", []))]
    if "if" in esquema:
        condiciones.append(("if", esquema))
    salida = []
    for donde, c in condiciones:
        if "if" not in c:
            raise NoSoportado(f"{donde}: solo condiciones if/then/else en la raíz")
        cuando = json.dumps(c["if"].get("properties", c["if"]), ensure_ascii=False,
                            separators=(",", ":"))  # fmt: skip
        salida.append(f"//   {donde} si {cuando}")
    return salida


def generar(
    esquema: dict,
    buscar: Callable[[str], dict] = leer_esquema,
    nombre: str = NOMBRE,
    origen: str = "viewer-package-1",
) -> str:
    raiz = {k: v for k, v in esquema.items() if k not in ("allOf", "if", "then", "else")}
    cuerpo = _objeto(raiz, buscar, "raíz", "")
    if ajenas := sorted(set(raiz) - SIN_EFECTO - CON_EFECTO):
        raise NoSoportado(f"raíz: construcción no soportada: {', '.join(ajenas)}")
    cabecera = [
        f"// GENERADO por scripts/gen_tipos_visor.py desde contracts/schemas/{origen}. No editar.",
        "// Regenerar: pixi run gen-tipos-visor",
    ]
    if pendientes := _no_expresadas(esquema):
        cabecera += ["// Condiciones del esquema no expresadas en el tipo:", *pendientes]
    return "\n".join([*cabecera, "", f"export interface {nombre} {cuerpo}", ""])


def main() -> None:
    for entrada, salida, nombre in (
        (ENTRADA, SALIDA, NOMBRE),
        (ENTRADA_NOTA, SALIDA_NOTA, NOMBRE_NOTA),
    ):
        esquema = json.loads(entrada.read_text(encoding="utf-8"))
        texto = generar(esquema, nombre=nombre, origen=entrada.name.removesuffix(".schema.json"))
        salida.write_text(texto, encoding="utf-8", newline="\n")
        print(f"escrito {salida.relative_to(RAIZ).as_posix()}")


if __name__ == "__main__":
    main()
