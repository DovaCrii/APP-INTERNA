"""QA de control vertical de un MDT con puntos de COMPROBACIÓN (ADR 0034, T9). Python puro + NumPy.

El kernel recibe la grilla ya leída por el worker (no conoce rásteres) y los puntos de control. Principios:

- Solo puntos de rol COMPROBACION. Un punto de AJUSTE (el que sirvió para ajustar o georreferenciar) o un id
  declarado como de ajuste se rechaza con `ErrorQA`: medir contra lo que se usó para ajustar subestima el error.
- Método de reporte: RMSE vertical de `cota_mdt − cota_control`, con la cota del MDT = celda que contiene al punto
  (sin interpolar). El método no usa umbrales de ninguna norma.
- Sin valores por omisión: la tolerancia (mm) y el mínimo de puntos los entrega quien llama (con fuente o FIXTURE).
- Marcos distintos entre MDT y puntos, sin puntos o menos del mínimo evaluable: `NO_EVALUADO` con motivo y sin cifras.
- No valida EPSG ni datum ni que las unidades sean metros (C-15 abierta).
"""

from __future__ import annotations

import math

import numpy as np

ESTADO_CALCULADO = "CALCULADO"
ESTADO_NO_EVALUADO = "NO_EVALUADO"
ROL_COMPROBACION = "COMPROBACION"
DENTRO = "DENTRO_DE_LA_TOLERANCIA_DECLARADA"
FUERA = "FUERA_DE_LA_TOLERANCIA_DECLARADA"
REFERENCIA_METODO = (
    "RMSE vertical de (cota MDT − cota de control) sobre puntos de comprobación independientes del ajuste; "
    "método de reporte según ASPRS Positional Accuracy Standards for Digital Geospatial Data, Ed. 2 v2 (solo la "
    "forma de calcular y reportar; sin sus umbrales) y estructura de informe de ISO 19157-1"
)
QUE_NO_DEMUESTRA = (
    "No demuestra que el control «cumpla» norma alguna: la tolerancia es la declarada con fuente o FIXTURE.",
    "No demuestra exactitud absoluta ni que el marco esté validado ni que las cotas estén en el mismo datum vertical.",
    "El RMSE solo describe los puntos de comprobación entregados; no se extrapola a todo el MDT.",
)


class ErrorQA(ValueError):
    """Entrada inválida: punto de AJUSTE como COMPROBACION, ids repetidos o valores no finitos."""


def _finito(nombre: str, v) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError) as e:
        raise ErrorQA(f"{nombre}: no es un número") from e
    if not math.isfinite(f):
        raise ErrorQA(f"{nombre}: debe ser finito")
    return f


def _positivo(nombre: str, v) -> float:
    f = _finito(nombre, v)
    if not f > 0.0:
        raise ErrorQA(f"{nombre}: debe ser > 0")
    return f


def no_evaluado(motivo: str, **extra) -> dict:
    return {"estado": ESTADO_NO_EVALUADO, "motivo": motivo, "resultado": None, **extra}


def validar_puntos(puntos: list[dict], ids_ajuste) -> list[dict]:
    """Rechaza (ErrorQA) todo punto que no sea COMPROBACION, ids repetidos y cualquier id declarado de ajuste."""
    ajuste = set(ids_ajuste)
    vistos: set[str] = set()
    out = []
    for p in puntos:
        pid = p.get("id")
        if not isinstance(pid, str) or not pid:
            raise ErrorQA("punto sin id")
        if p.get("rol") != ROL_COMPROBACION:
            raise ErrorQA(
                f"{pid}: rol {p.get('rol')!r}; solo se admiten puntos de {ROL_COMPROBACION}"
            )
        if pid in ajuste:
            raise ErrorQA(f"{pid}: punto de ajuste usado como comprobación")
        if pid in vistos:
            raise ErrorQA(f"{pid}: id repetido")
        vistos.add(pid)
        out.append(
            {
                "id": pid,
                "rol": ROL_COMPROBACION,
                "e_m": _finito(f"{pid}.e_m", p.get("e_m")),
                "n_m": _finito(f"{pid}.n_m", p.get("n_m")),
                "cota_control_m": _finito(f"{pid}.cota_control_m", p.get("cota_control_m")),
            }
        )
    return out


def qa_control(
    puntos: list[dict],
    *,
    celdas,
    origen: tuple[float, float],
    ancho_celda_m: float,
    alto_celda_m: float,
    nodata: float | None,
    marco_mdt: str,
    marco_puntos: str,
    ids_ajuste,
    tolerancia_rmse_mm: float,
    puntos_minimos: int,
) -> dict:
    """RMSE vertical del MDT contra puntos de COMPROBACION. `origen` es la esquina (E, N) superior izquierda."""
    if not marco_mdt or not marco_puntos:
        raise ErrorQA("marco_mdt y marco_puntos son obligatorios")
    tol = _positivo("tolerancia_rmse_mm", tolerancia_rmse_mm)
    if (
        isinstance(puntos_minimos, bool)
        or not isinstance(puntos_minimos, int)
        or puntos_minimos < 1
    ):
        raise ErrorQA("puntos_minimos: debe ser un entero >= 1")
    ancho, alto = _positivo("ancho_celda_m", ancho_celda_m), _positivo("alto_celda_m", alto_celda_m)
    g = np.asarray(celdas, dtype=np.float64)
    if g.ndim != 2 or g.size == 0:
        raise ErrorQA("celdas: debe ser una matriz 2D no vacía")
    pts = validar_puntos(puntos, ids_ajuste)  # el rechazo por rol/ajuste precede a todo NO_EVALUADO
    base = {"marco_id": marco_mdt, "marco_puntos_id": marco_puntos, "puntos": []}
    if marco_mdt != marco_puntos:
        return no_evaluado(
            "MARCOS_DISTINTOS", **{**base, "puntos": _sin_evaluar(pts, "NO_EVALUADO")}
        )
    if not pts:
        return no_evaluado("SIN_PUNTOS_COMPROBACION", **base)

    x0, y0 = origen
    filas, columnas = g.shape
    detalle, dz = [], []
    for p in pts:
        col = math.floor((p["e_m"] - x0) / ancho)
        fila = math.floor((y0 - p["n_m"]) / alto)
        estado, cota, d = "FUERA_DE_GRILLA", None, None
        if 0 <= fila < filas and 0 <= col < columnas:
            v = g[fila, col]
            if not math.isfinite(v) or (nodata is not None and v == nodata):
                estado = "SIN_DATO"
            else:
                estado, cota = "EVALUADO", float(v)
                d = (cota - p["cota_control_m"]) * 1000.0
                dz.append(d)
        detalle.append({**p, "estado": estado, "cota_mdt_m": cota, "dz_mm": d})
    base["puntos"] = detalle
    if len(dz) < puntos_minimos:
        return no_evaluado("PUNTOS_INSUFICIENTES", **base)
    a = np.asarray(dz)
    rmse = float(math.sqrt(float(np.mean(a * a))))
    return {
        "estado": ESTADO_CALCULADO,
        "motivo": None,
        **base,
        "resultado": {
            "puntos_evaluados_adim": len(dz),
            "rmse_z_mm": rmse,
            "sesgo_z_mm": float(a.mean()),
            "max_abs_dz_mm": float(np.abs(a).max()),
            "comparacion_tolerancia": DENTRO if rmse <= tol else FUERA,
        },
    }


def _sin_evaluar(pts: list[dict], estado: str) -> list[dict]:
    return [{**p, "estado": estado, "cota_mdt_m": None, "dz_mm": None} for p in pts]
