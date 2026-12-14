"""Textos es-CL y lectura/escritura de números de la topografía (ficha UI Topo/G1).

Todo texto que una persona lee y que los servicios producen vive aquí, para que la UI (T11, T14) y las
pruebas lo compartan. Nada de lo que sigue es un valor de ingeniería.

Números (regla dura 8): la entrada admite UN solo separador decimal (coma o punto) y ningún separador de
miles. `1,5` y `1.5` valen 1,5; `1.234` vale 1,234 (un solo separador es decimal); `1.234,5` y `1.234.567` se
rechazan. El servidor trabaja en float64. Para la pantalla se usa la representación más corta que vuelve al
mismo float64 (`repr`), con coma, sin miles; la copia técnica usa punto. Ida y vuelta con diferencia 0.
"""

from __future__ import annotations

import math
import re
from decimal import Decimal

MSJ_SEPARADOR = "Use un solo separador decimal, sin separador de miles."
MSJ_NUMERO_INVALIDO = "Valor numérico no válido."
MSJ_CONFIRMAR = "Falta la confirmación explícita de una persona: el estado no cambia."
MSJ_ESTADO_NO_SUBE = "El estado de georreferencia no puede subir sin una acción humana declarada."
MSJ_VALIDADOR_IGUAL = "El validador debe ser una persona distinta de quien declaró."
MSJ_SIN_FUENTE = "Todo valor de ingeniería exige una fuente citada."
MSJ_MOTIVO_ARCHIVO = "Archivar exige un motivo; no se elimina."

FRASE_NO_VALIDADA = (
    "Georreferencia NO validada: la plataforma no valida EPSG ni datum, "
    "solo exige declararlos y los compara por igualdad."
)
FRASE_VINCULO_NO_RIGUROSO = (
    "Un PTL o un vínculo no es una transformación geodésica rigurosa; "
    "la exactitud absoluta no está demostrada."
)
QUE_NO_DEMUESTRA = (FRASE_NO_VALIDADA, FRASE_VINCULO_NO_RIGUROSO)
QUE_NO_DEMUESTRA_VINCULO = (
    "Un vínculo no es una transformación geodésica rigurosa: un PTL no es una similitud exacta.",
    "Que los residuos sean pequeños no prueba la exactitud absoluta de ningún levantamiento.",
)

_DECIMAL = re.compile(r"^[+-]?\d+(?:[.,]\d+)?$")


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


def mostrar_decimal(x: float) -> str:
    """Texto de pantalla es-CL: coma decimal, sin separador de miles."""
    return copia_tecnica(x).replace(".", ",")


def anuncio_baja(anterior: str, nuevo: str, motivo: str) -> str:
    return f"El estado de georreferencia bajó de {anterior} a {nuevo}: {motivo}."


def aviso_residuo(punto_id: str, valor_mm: float, tolerancia_mm: float) -> str:
    return (
        f"Residuo en {punto_id} supera la tolerancia "
        f"({mostrar_decimal(valor_mm)} mm > {mostrar_decimal(tolerancia_mm)} mm)"
    )
