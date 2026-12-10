"""Lint de contracts/schemas: regla de unidades por sufijo y validez de los esquemas.

- Toda propiedad number/integer termina en _m, _mm, _pct, _deg, _s, _kg, _hh o un sufijo SI hidráulico (_pa, _m3_s, ...),
  o está en la lista blanca.
- Todo objeto con `valor` o `limite` numérico tiene `unidad` en sus properties.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

SUFIJOS = (
    "_m",
    "_mm",
    "_pct",
    "_deg",
    "_s",
    "_kg",
    "_hh",
    # Hidráulica (ADR 0025, encargo H1): unidades SI.
    "_pa",
    "_m3_s",
    "_m_s",
    "_kg_m3",
    "_pa_s",
    "_m2_s",
    "_k",
    "_w",
    "_rad_s",
    "_frac",
    "_adim",
)
LISTA_BLANCA = {
    "sdr",
    "factor_escala",
    "version",
    "numero",
    "escala_denominador",
    "epsg",
    "valor",
    "limite",
    "ok",
    "falla",
    "no_evaluado",
    "agregado",
    "quitado",
    "desplazado",
    "modificado",
    "sin_cambio",
    "peso_valor",
    "tamano_bytes",
    "version_numero",
    "design_version_numero",
    # Extensión menor respecto de la ficha: versión base del changeset (entero sin unidad física).
    "base_version",
    # Visor (encargo 2): opacidad 0..1 (adimensional), id correlativo del boceto, versión del modelo.
    "opacidad",
    "id",
    "modelo_version",
}


def _es_numerico(sub: dict) -> bool:
    t = sub.get("type")
    tipos = t if isinstance(t, list) else [t]
    return any(x in ("number", "integer") for x in tipos)


def _recorrer(nodo, ruta, hallazgos):
    if isinstance(nodo, dict):
        props = nodo.get("properties")
        if isinstance(props, dict):
            for nombre, sub in props.items():
                if isinstance(sub, dict) and _es_numerico(sub):
                    if not (nombre.endswith(SUFIJOS) or nombre in LISTA_BLANCA):
                        hallazgos.append(f"{ruta}/properties/{nombre}: número sin sufijo de unidad")
            for campo in ("valor", "limite"):
                sub = props.get(campo)
                if isinstance(sub, dict) and _es_numerico(sub) and "unidad" not in props:
                    hallazgos.append(f"{ruta}: tiene '{campo}' numérico pero no 'unidad'")
        for clave, valor in nodo.items():
            _recorrer(valor, f"{ruta}/{clave}", hallazgos)
    elif isinstance(nodo, list):
        for i, valor in enumerate(nodo):
            _recorrer(valor, f"{ruta}[{i}]", hallazgos)


def revisar(esquema: dict) -> list[str]:
    hallazgos: list[str] = []
    try:
        Draft202012Validator.check_schema(esquema)
    except Exception as e:  # noqa: BLE001
        hallazgos.append(f"esquema inválido: {e}")
    _recorrer(esquema, "", hallazgos)
    return hallazgos


def main() -> int:
    raiz = Path(__file__).resolve().parent.parent / "contracts" / "schemas"
    total = 0
    for ruta in sorted(raiz.glob("*.schema.json")):
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        for h in revisar(datos):
            print(f"{ruta.name}: {h}")
            total += 1
    print(f"lint_schemas: {total} hallazgos")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
