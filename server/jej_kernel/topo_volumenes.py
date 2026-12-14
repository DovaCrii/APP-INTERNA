"""Volúmenes por prismas entre dos superficies en grilla (ADR 0034, T7). Python puro + NumPy: sin Django, PDAL ni GDAL.

Cada celda válida aporta un prisma de base `ancho × alto` (m²) y altura `cota_a − cota_b` (m). El kernel no
conoce rásteres: recibe matrices ya leídas por el worker. Principios:

- Sin valores por omisión: tamaño de celda y centinela `nodata` los entrega quien llama; no hay tolerancias aquí.
- Dos superficies solo se comparan si comparten `marco_id` y la misma grilla (forma y origen idénticos); si no,
  el resultado es `NO_EVALUADO` con el motivo, sin ningún volumen (no se reproyecta ni se remuestrea).
- Una celda con dato en una sola superficie (o NaN) no se evalúa y se cuenta aparte; el área evaluada se informa.
- Unidades: metros y metros cúbicos, según lo que declare el derivado de origen; no se verifica el datum.
"""

from __future__ import annotations

import math

import numpy as np

ESTADO_CALCULADO = "CALCULADO"
ESTADO_NO_EVALUADO = "NO_EVALUADO"
QUE_NO_DEMUESTRA = (
    "No demuestra exactitud absoluta: el volumen es el de la discretización en prismas de las dos superficies.",
    "No demuestra que el marco esté validado ni que las cotas estén en el mismo datum vertical.",
)


def no_evaluado(motivo: str, **extra) -> dict:
    return {"estado": ESTADO_NO_EVALUADO, "motivo": motivo, **extra}


def _matriz(nombre: str, cotas) -> np.ndarray:
    a = np.asarray(cotas, dtype=np.float64)
    if a.ndim != 2 or a.size == 0:
        raise ValueError(f"{nombre}: debe ser una matriz 2D no vacía")
    return a


def _positivo(nombre: str, v: float) -> float:
    v = float(v)
    if not (math.isfinite(v) and v > 0.0):
        raise ValueError(f"{nombre}: debe ser un número finito > 0")
    return v


def volumen_prismas(
    cotas_a,
    cotas_b,
    *,
    ancho_celda_m: float,
    alto_celda_m: float,
    nodata: float | None,
    marco_a: str,
    marco_b: str,
    origen_a: tuple[float, float],
    origen_b: tuple[float, float],
) -> dict:
    """Volumen entre la superficie A y la B (A − B) por prismas de celda.

    Devuelve `volumen_sobre_m3` (A por encima de B), `volumen_bajo_m3` (A por debajo, en positivo),
    `neto_m3 = sobre − bajo`, `area_evaluada_m2` y los conteos de celdas. `origen_*` es la esquina (E, N) de la grilla.
    """
    a, b = _matriz("cotas_a", cotas_a), _matriz("cotas_b", cotas_b)
    ancho = _positivo("ancho_celda_m", ancho_celda_m)
    alto = _positivo("alto_celda_m", alto_celda_m)
    if not marco_a or not marco_b:
        raise ValueError("marco_a y marco_b son obligatorios")
    if marco_a != marco_b:
        return no_evaluado("MARCOS_DISTINTOS", marco_a=marco_a, marco_b=marco_b)
    if a.shape != b.shape or tuple(origen_a) != tuple(origen_b):
        return no_evaluado("GRILLAS_DISTINTAS", forma_a=list(a.shape), forma_b=list(b.shape))

    def valido(m: np.ndarray) -> np.ndarray:
        ok = np.isfinite(m)
        return ok if nodata is None else ok & (m != nodata)

    ok = valido(a) & valido(b)
    n_ok = int(ok.sum())
    if n_ok == 0:
        return no_evaluado("SIN_CELDAS_COMUNES", celdas_totales=int(a.size))
    dz = a[ok] - b[ok]
    area_celda = ancho * alto
    sobre = float(dz[dz > 0].sum()) * area_celda
    bajo = float(-dz[dz < 0].sum()) * area_celda
    return {
        "estado": ESTADO_CALCULADO,
        "marco_id": marco_a,
        "volumen_sobre_m3": sobre,
        "volumen_bajo_m3": bajo,
        "neto_m3": sobre - bajo,
        "area_evaluada_m2": n_ok * area_celda,
        "celdas_evaluadas": n_ok,
        "celdas_excluidas": int(a.size) - n_ok,
        "que_no_demuestra": list(QUE_NO_DEMUESTRA),
    }
