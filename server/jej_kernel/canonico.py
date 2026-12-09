"""Forma canónica y SHA-256 del route-model (jej.canonico/2). Mismo algoritmo existe en TS.

Reglas (Opus, revisión del encargo 1):
- Copia sin la clave `relojes`; colecciones nodos/tramos/componentes/soportes ordenadas por id.
- Redondeo por sufijo de la clave: _mm -> 3 decimales; _pct -> 4; resto (_m, _deg, otros) -> 6.
- El redondeo se hace escalando (y = x*10^d) y con medio-par explícito (sin round/toFixed del lenguaje);
  la salida se construye con aritmética entera, sin notación exponencial ni ceros finales.
- Un float de valor entero se emite como entero; -0 se emite como 0; NaN e infinitos se rechazan.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math

CANONICO_VERSION = "jej.canonico/2"
COLECCIONES = ("nodos", "tramos", "componentes", "soportes")
_LIMITE_ENTERO = 2.0**53


def _decimales(clave: str) -> int:
    if clave.endswith("_mm"):
        return 3
    if clave.endswith("_pct"):
        return 4
    return 6


def formatear_numero(x, clave: str = "") -> str:
    if isinstance(x, bool):
        raise TypeError("bool no es número")
    if isinstance(x, int):
        return str(x)
    if math.isnan(x) or math.isinf(x):
        raise ValueError("NaN/Inf no permitidos en la forma canónica")
    d = _decimales(clave)
    escala = 10**d
    escalado = x * float(escala)
    if abs(escalado) >= _LIMITE_ENTERO:
        raise ValueError(f"valor fuera de rango para la forma canónica: {x}")
    n = math.floor(escalado)
    resto = escalado - n
    if resto > 0.5 or (resto == 0.5 and n % 2 != 0):
        n += 1
    signo = "-" if n < 0 else ""
    entero, frac = divmod(abs(n), escala)
    texto_frac = str(frac).rjust(d, "0").rstrip("0")
    return f"{signo}{entero}" + (f".{texto_frac}" if texto_frac else "")


def _emitir(v, clave: str = "") -> str:
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, (int, float)):
        return formatear_numero(v, clave)
    if isinstance(v, list):
        return "[" + ",".join(_emitir(i, clave) for i in v) + "]"
    if isinstance(v, dict):
        return (
            "{"
            + ",".join(
                json.dumps(k, ensure_ascii=False) + ":" + _emitir(v[k], k) for k in sorted(v)
            )
            + "}"
        )
    raise TypeError(type(v))


def texto_canonico(route: dict) -> str:
    r = copy.deepcopy(route)
    r.pop("relojes", None)
    for col in COLECCIONES:
        if col in r:
            r[col] = sorted(r[col], key=lambda e: e["id"])
    return _emitir(r)


def sha256_route(route: dict) -> str:
    return hashlib.sha256(texto_canonico(route).encode("utf-8")).hexdigest()
