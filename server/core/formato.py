"""Formato numérico es-CL para lo que se MUESTRA en gestión (ADR 0035, G1=c, G2).

Espejo de `web-viewer/src/ui/formato.ts`: coma decimal, punto de miles (siempre desde 1.000), signo menos U+2212,
«sin dato» para ausentes y un negativo que redondea a cero no lleva signo. Es solo presentación: no calcula nada
ni fija valores de ingeniería.

Ingreso y copia técnica NO se reimplementan: viven en `topografia.textos` (`leer_decimal`, `copia_tecnica`) y se
reexportan aquí. Ingreso: un solo separador decimal, sin separador de miles. Copia: punto decimal, sin miles,
exacta (vuelve al mismo float64).
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal

from topografia.textos import NumeroInvalido, copia_tecnica, leer_decimal

SIN_DATO = "sin dato"
MENOS = "−"

# Decimales de lectura por magnitud: criterio de presentación aprobado en G2 (m como el visor; mm = 1 [S]).
DECIMALES_M = 3
DECIMALES_MM = 1

__all__ = [
    "DECIMALES_M",
    "DECIMALES_MM",
    "MENOS",
    "SIN_DATO",
    "NumeroInvalido",
    "con_unidad",
    "copia_tecnica_o_vacio",
    "formato_es_cl",
    "leer_decimal",
    "metros",
    "milimetros",
]


def _valido(v: object) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)


def formato_es_cl(v: float | None, decimales: int) -> str:
    """489573.2143 con 3 decimales -> «489.573,214». Ausente, NaN o infinito -> «sin dato»."""
    if not _valido(v):
        return SIN_DATO
    exacto = Decimal(abs(v))  # valor binario exacto; redondeo half-up como `toFixed` del visor
    paso = Decimal(1).scaleb(-decimales)
    redondeado = exacto.quantize(paso, rounding=ROUND_HALF_UP)
    entera, _, frac = format(redondeado, "f").partition(".")
    agrupada = f"{int(entera):,}".replace(",", ".")
    cuerpo = f"{agrupada},{frac}" if frac else agrupada
    es_cero = redondeado == 0
    return f"{MENOS}{cuerpo}" if v < 0 and not es_cero else cuerpo


def metros(v: float | None) -> str:
    return formato_es_cl(v, DECIMALES_M)


def milimetros(v: float | None) -> str:
    return formato_es_cl(v, DECIMALES_MM)


def con_unidad(v: float | None, unidad: str, decimales: int) -> str:
    """«10,000 m»; ausente -> «sin dato» sin unidad huérfana."""
    return f"{formato_es_cl(v, decimales)} {unidad}" if _valido(v) else SIN_DATO


def copia_tecnica_o_vacio(v: float | None) -> str:
    """Texto para el portapapeles: exacto, punto decimal, sin miles, signo ASCII; ausente -> cadena vacía."""
    if not _valido(v):
        return ""
    return copia_tecnica(0.0 if v == 0 else v)  # sin «-0.0»
