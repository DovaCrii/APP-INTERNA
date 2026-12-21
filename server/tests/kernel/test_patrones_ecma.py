"""Encargo 23: `pattern` con semántica ECMA-262 en el validador de contratos (opción K).

JSON Schema 2020-12 usa ECMA-262: sin el flag `m`, `$` es el fin absoluto. El `re` de Python
también calza `$` antes de un `\\n` final. `contratos._Validador` lo emula con `\\Z`.
Ningún esquema de `contracts/` cambia; estas pruebas fijan el comportamiento del validador.
"""

from __future__ import annotations

import json
import re

import pytest
from jej_kernel import contratos as c
from jsonschema import Draft202012Validator

RAIZ = c.RAIZ
ESQUEMAS = sorted((RAIZ / "contracts" / "schemas").glob("*.schema.json"))

# Único patrón sin muestra en los fixtures (hoy no hay resultado hidráulico con `motor` en ellos).
MUESTRA_FIJA = {r"^[a-z0-9_.]+@[0-9][0-9A-Za-z.+-]*$": "motor_x@1.0"}


def _patrones() -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []

    def rec(o, ruta):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "pattern" and isinstance(v, str):
                    out.append((ruta, v))
                rec(v, f"{ruta}/{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                rec(v, f"{ruta}/{i}")

    for f in ESQUEMAS:
        rec(json.loads(f.read_text(encoding="utf-8")), f.name)
    return out


def _textos_fixtures() -> set[str]:
    out: set[str] = set()

    def rec(o):
        if isinstance(o, str):
            out.add(o)
        elif isinstance(o, dict):
            for v in o.values():
                rec(v)
        elif isinstance(o, list):
            for v in o:
                rec(v)

    for base in ("contracts/fixtures", "scripts/datos_fx"):
        for f in (RAIZ / base).rglob("*.json"):
            rec(json.loads(f.read_text(encoding="utf-8")))
    return out


PATRONES = _patrones()
TEXTOS = _textos_fixtures()
ANCLADOS = [(r, p) for r, p in PATRONES if p.endswith("$")]
ID_COMUN = "urn:jej:schema:common:1"


def _valido_ecma(patron: str, texto: str) -> bool:
    return c._Validador({"type": "string", "pattern": patron}).is_valid(texto)


def _valido_python(patron: str, texto: str) -> bool:
    """Validador sin extender (comportamiento previo, con `$` de Python)."""
    return Draft202012Validator({"type": "string", "pattern": patron}).is_valid(texto)


def _muestra(patron: str) -> str:
    if patron in MUESTRA_FIJA:
        return MUESTRA_FIJA[patron]
    comp = c._compilar(patron)
    candidatos = sorted(t for t in TEXTOS if comp.search(t))
    assert candidatos, f"sin muestra en los fixtures para {patron!r}"
    return candidatos[0]


def test_inventario_de_patrones():
    # 44 = 43 anclados con `$` + 1 sin anclas (`contains` de survey-frame-1).
    assert len(ANCLADOS) >= 43
    assert [p for _, p in PATRONES if not p.endswith("$")] == ["Georreferencia NO validada"]


# 1. Negativo: los patrones anclados rechazan un `\n` final.
@pytest.mark.parametrize("ruta,patron", ANCLADOS, ids=[f"{r}" for r, _ in ANCLADOS])
def test_negativo_salto_final_en_cada_patron(ruta, patron):
    ok = _muestra(patron)
    assert _valido_ecma(patron, ok), "la muestra válida debe seguir pasando"
    assert not _valido_ecma(patron, ok + "\n")
    assert not _valido_ecma(patron, ok + "\n\n")


def test_negativo_fijos_en_contratos_reales():
    sha = "a" * 64
    assert c.errores_ref(f"{ID_COMUN}#/$defs/sha256", sha) == []
    assert c.errores_ref(f"{ID_COMUN}#/$defs/sha256", sha + "\n")
    assert c.errores_ref(f"{ID_COMUN}#/$defs/id", "FX-MARCO-6") == []
    assert c.errores_ref(f"{ID_COMUN}#/$defs/id", "FX-MARCO-6\n")
    guid = "0123456789ABCDEFGHIJ$_"[:22]
    ref_guid = "urn:jej:schema:model-manifest:1#/properties/elementos/items/properties/ifc_guid"
    assert c.errores_ref(ref_guid, guid) == []
    assert c.errores_ref(ref_guid, guid + "\n")
    ref_cons = "urn:jej:schema:schedule-csv:1#/properties/consulta_elementos"
    assert c.errores_ref(ref_cons, "") == []
    assert c.errores_ref(ref_cons, "\n")
    ref_ruta = "urn:jej:schema:project-package:1#/$defs/ruta"
    assert c.errores_ref(ref_ruta, "a/b.json") == []
    assert c.errores_ref(ref_ruta, "a/b.json\n")
    assert c.errores_ref(ref_ruta, "a/../b")


def test_mensaje_de_error_como_jsonschema():
    (msg,) = c.errores_ref(f"{ID_COMUN}#/$defs/sha256", "zz")
    assert msg == f"(raíz): {'zz'!r} does not match {'^[0-9a-f]{64}$'!r}"


# 2. Positivo: los fixtures validan con el validador extendido (además de `test_contratos.py`,
# que corre todos los fixtures de contratos con `contratos.validar`).
@pytest.mark.parametrize("ruta,patron", ANCLADOS, ids=[f"{r}" for r, _ in ANCLADOS])
def test_positivos_sin_cambio(ruta, patron):
    ok = _muestra(patron)
    assert _valido_ecma(patron, ok) == _valido_python(patron, ok) is True


# 3. `$` dentro de una clase de caracteres sigue siendo literal.
def test_dolar_dentro_de_clase_es_literal():
    patron = "^[0-9A-Za-z_$]{22}$"
    assert _valido_ecma(patron, "$" * 22)
    assert not _valido_ecma(patron, "$" * 21 + "\n")
    assert c._traducir_pattern(patron) == r"^[0-9A-Za-z_$]{22}\Z"


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        (r"^a\$$", r"^a\$\Z"),  # `\$` escapado se conserva
        (r"^[]$]+$", r"^[]$]+\Z"),  # `]` tras `[` es literal
        (r"^[^]$]+$", r"^[^]$]+\Z"),
        (r"^[\]$]+$", r"^[\]$]+\Z"),  # `\]` dentro de la clase
        (r"^(a|b)$", r"^(a|b)\Z"),
        (r"(^a$|b)", r"(^a\Z|b)"),
        (r"(?=a$)b$", r"(?=a\Z)b\Z"),
        ("sin anclas", "sin anclas"),
    ],
)
def test_traductor(entrada, esperado):
    assert c._traducir_pattern(entrada) == esperado


# 4. Alternancia vacía.
def test_alternancia_vacia():
    patron = next(p for _, p in PATRONES if p.startswith("^(|ids:"))
    assert _valido_ecma(patron, "")
    assert not _valido_ecma(patron, "\n")


# 5. Paridad: sin `\n` final, el patrón traducido decide igual que el original de Python.
def test_paridad_sin_salto_final():
    muestras = sorted(TEXTOS) + ["", "x", " ", "a b", "A" * 70]
    muestras += [m + s for m in sorted(TEXTOS)[:60] for s in ("x", " ", "/", "\t")]
    assert not any(m.endswith("\n") for m in muestras)
    for _, patron in PATRONES:
        for m in muestras:
            assert _valido_ecma(patron, m) == _valido_python(patron, m), (patron, m)


# 6. Sin anclas: el `contains` de survey-frame-1 no cambia.
def test_patron_sin_anclas_no_cambia():
    patron = "Georreferencia NO validada"
    assert c._traducir_pattern(patron) == patron
    assert _valido_ecma(patron, "x Georreferencia NO validada y\n")


def test_todos_los_patrones_compilan():
    for _, patron in PATRONES:
        re.compile(c._traducir_pattern(patron))


def test_no_cadenas_no_se_validan():
    assert c._Validador({"pattern": "^a$"}).is_valid(5) is True


# 7. Control de la prueba: con el validador sin extender, el caso negativo PASA (el hueco real).
@pytest.mark.parametrize("texto", ["a" * 64 + "\n"])
def test_control_validador_sin_extender_acepta_salto_final(texto):
    patron = "^[0-9a-f]{64}$"
    assert _valido_python(patron, texto) is True  # hueco original
    assert _valido_ecma(patron, texto) is False  # corregido


def test_control_el_validador_sin_extender_acepta_el_salto_en_los_patrones_sin_proteccion():
    """Todos los anclados salvo los 4 de `aerogeo-flight-1` (que ya traen `(?!\\n)`) tenían el hueco."""
    sin_proteccion = [(r, p) for r, p in ANCLADOS if r"(?!\n)" not in p and "\\x00-\\x1f" not in p]
    assert len(sin_proteccion) >= 39
    for _, patron in sin_proteccion:
        assert _valido_python(patron, _muestra(patron) + "\n") is True, patron
