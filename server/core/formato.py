"""Formato numérico es-CL para lo que se MUESTRA en gestión (ADR 0035, G1=c, G2).

Espejo de `web-viewer/src/ui/formato.ts`: coma decimal, punto de miles (siempre desde 1.000), signo menos U+2212,
«sin dato» para ausentes y un negativo que redondea a cero no lleva signo. Es solo presentación: no calcula nada
ni fija valores de ingeniería.

Ingreso y copia técnica (`leer_decimal`, `copia_tecnica`) viven aquí y `topografia.textos` los
reexporta. Ingreso: un solo separador decimal, sin separador de miles. Copia: punto decimal, sin miles,
exacta (vuelve al mismo float64).
"""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone

SIN_DATO = "sin dato"
MENOS = "−"

# Decimales de lectura por magnitud: criterio de presentación aprobado en G2 (m como el visor; mm = 1 [S]).
DECIMALES_M = 3
DECIMALES_MM = 1

MSJ_SEPARADOR = "Use un solo separador decimal, sin separador de miles."
MSJ_NUMERO_INVALIDO = "Valor numérico no válido."
_DECIMAL = re.compile(r"^[+-]?\d+(?:[.,]\d+)?$")

__all__ = [
    "DECIMALES_M",
    "DECIMALES_MM",
    "MENOS",
    "MSJ_NUMERO_INVALIDO",
    "MSJ_SEPARADOR",
    "SIN_DATO",
    "NumeroInvalido",
    "con_unidad",
    "coordenada",
    "copia_tecnica",
    "copia_tecnica_o_vacio",
    "fecha_hora_cl",
    "formato_es_cl",
    "leer_decimal",
    "metros",
    "milimetros",
    "truncar_medio",
]


class NumeroInvalido(ValueError):
    """Texto numérico rechazado; el mensaje es el que se muestra a la persona."""


def leer_decimal(texto: str | int | float) -> float:
    """Texto es-CL o técnico -> float64. Un número ya numérico pasa tal cual (si es finito)."""
    if isinstance(texto, bool):
        raise NumeroInvalido(MSJ_NUMERO_INVALIDO)
    if isinstance(texto, int | float):
        if not math.isfinite(texto):
            raise NumeroInvalido(MSJ_NUMERO_INVALIDO)
        return float(texto)
    if not isinstance(texto, str):
        raise NumeroInvalido(MSJ_NUMERO_INVALIDO)
    t = texto.strip()
    if sum(t.count(c) for c in ".,") > 1:
        raise NumeroInvalido(MSJ_SEPARADOR)
    if not _DECIMAL.match(t):
        raise NumeroInvalido(MSJ_NUMERO_INVALIDO)
    x = float(t.replace(",", "."))
    if not math.isfinite(x):
        raise NumeroInvalido(MSJ_NUMERO_INVALIDO)
    return x


def copia_tecnica(x: float) -> str:
    """Texto con punto decimal, posicional (sin notación científica), que vuelve exacto al mismo float64."""
    return format(Decimal(repr(float(x))), "f")


def _valido(v: object) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)


def formato_es_cl(v: float | None, decimales: int, miles: bool = True) -> str:
    """489573.2143 con 3 decimales -> «489.573,214» (con `miles=False`: «489573,214»). Ausente, NaN o infinito -> «sin dato»."""
    if not _valido(v):
        return SIN_DATO
    exacto = Decimal(abs(v))  # valor binario exacto; redondeo half-up como `toFixed` del visor
    paso = Decimal(1).scaleb(-decimales)
    redondeado = exacto.quantize(paso, rounding=ROUND_HALF_UP)
    entera, _, frac = format(redondeado, "f").partition(".")
    agrupada = f"{int(entera):,}".replace(",", ".") if miles else str(int(entera))
    cuerpo = f"{agrupada},{frac}" if frac else agrupada
    es_cero = redondeado == 0
    return f"{MENOS}{cuerpo}" if v < 0 and not es_cero else cuerpo


def metros(v: float | None) -> str:
    return formato_es_cl(v, DECIMALES_M)


def coordenada(v: float | None) -> str:
    """E/N/EL en metros (D-NUM): coma decimal, 3 decimales y SIN separador de miles: 489573.2143 -> «489573,214»."""
    return formato_es_cl(v, DECIMALES_M, miles=False)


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


# Truncado al medio de identificadores largos (SHA, jej_id): 8 + «…» + 6, como `truncarMedio` del visor.
TRUNCADO_INICIO = 8
TRUNCADO_FIN = 6


def truncar_medio(texto: str, ini: int = TRUNCADO_INICIO, fin: int = TRUNCADO_FIN) -> str:
    """Un texto que cabe entero se devuelve igual; el completo debe quedar siempre en el DOM (lo hace la plantilla)."""
    if not isinstance(texto, str):
        return SIN_DATO
    return texto if len(texto) <= ini + fin + 1 else f"{texto[:ini]}…{texto[-fin:]}"


def fecha_hora_cl(valor: datetime | str | None) -> str:
    """«dd-mm-aaaa hh:mm» en la hora de Chile (America/Santiago). Acepta datetime o ISO 8601 con «Z»; ausente -> «sin dato»."""
    if isinstance(valor, str):
        try:
            valor = datetime.fromisoformat(valor.replace("Z", "+00:00"))
        except ValueError:
            return SIN_DATO
    if not isinstance(valor, datetime):
        return SIN_DATO
    if timezone.is_naive(valor):
        valor = timezone.make_aware(valor, UTC)
    return timezone.localtime(valor).strftime("%d-%m-%Y %H:%M")
