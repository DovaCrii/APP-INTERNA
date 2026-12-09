"""Forma canónica y SHA-256 del route-model (ficha §5.3). Mismo algoritmo existe en TS.

- Copia profunda, sin la clave `relojes`.
- Floats redondeados por sufijo de clave: _m -> 6 decimales; _mm -> 3; _pct -> 4; _deg -> 6; otros -> 6.
  -0.0 -> 0.0.
- Detalle necesario para igualdad Python/TS: un float de valor entero se emite como entero
  (JSON.stringify de TS no distingue 100.0 de 100).
- Colecciones nodos, tramos, componentes y soportes ordenadas por id.
- json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False) en UTF-8 -> SHA-256 hex.
"""

from __future__ import annotations

import copy
import hashlib
import json

COLECCIONES = ("nodos", "tramos", "componentes", "soportes")


def _decimales(clave: str) -> int:
    if clave.endswith("_mm"):
        return 3
    if clave.endswith("_pct"):
        return 4
    return 6  # _m, _deg y otros floats


def _num(valor: float, clave: str):
    r = round(valor, _decimales(clave))
    if r == 0:
        r = 0.0
    if float(r).is_integer():
        return int(r)
    return r


def _normalizar(nodo, clave=""):
    if isinstance(nodo, bool) or nodo is None or isinstance(nodo, str):
        return nodo
    if isinstance(nodo, int):
        return nodo
    if isinstance(nodo, float):
        return _num(nodo, clave)
    if isinstance(nodo, list):
        return [_normalizar(v, clave) for v in nodo]
    if isinstance(nodo, dict):
        return {k: _normalizar(v, k) for k, v in nodo.items()}
    raise TypeError(type(nodo))


def canonico(route: dict) -> dict:
    r = copy.deepcopy(route)
    r.pop("relojes", None)
    for col in COLECCIONES:
        if col in r:
            r[col] = sorted(r[col], key=lambda e: e["id"])
    return _normalizar(r)


def texto_canonico(route: dict) -> str:
    return json.dumps(canonico(route), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_route(route: dict) -> str:
    return hashlib.sha256(texto_canonico(route).encode("utf-8")).hexdigest()
