"""Vínculo entre marcos (ADR 0032, ficha G1): similitud 2D (Helmert de 4 parámetros) más Δh constante.

H(E, N, EL) = (tx + k·R(θ)·(E, N), EL + Δh), ajustada por mínimos cuadrados (forma cerrada, sin numpy) con los
puntos de uso AJUSTE; los de uso COMPROBACION no entran en el ajuste y miden el resultado de forma independiente.
`componer` combina H con el `Marco` del levantamiento y devuelve un `Marco` nuevo SIN tocar geo-core.

NO es una transformación geodésica rigurosa: un PTL no es una similitud exacta; por eso se exigen residuos
y comprobación independiente. Los umbrales de degeneración numérica (`_DEGENERADO_*`) son criterios de rango
de la matriz, no valores de ingeniería. Los límites de escala (0,9; 1,1) son los de `georeference/1`.
Python puro; usa solo `geo.Marco` como tipo de resultado.
"""

from __future__ import annotations

import math

from jej_kernel import geo

# Fuente: contracts/schemas/georeference-1.schema.json, factor_escala (exclusiveMinimum 0.9, exclusiveMaximum 1.1).
# Clasificación: umbral numérico (guarda de coherencia de unidades), no de ingeniería.
ESCALA_MIN, ESCALA_MAX = 0.9, 1.1
# Umbrales de degeneración: umbrales numéricos (condicionamiento del ajuste), no de ingeniería.
_DEGENERADO_ABS = 1e-12  # varianza total de los puntos de origen: todos coincidentes
_DEGENERADO_REL = 1e-9  # λ2/λ1 de la dispersión: puntos colineales
MENSAJE_ESCALA = "Escala fuera de rango: revise unidades (¿mm frente a m?)"
MENSAJE_COLINEALES = "Puntos colineales: el vínculo no se puede calcular"
MENSAJE_COINCIDENTES = "Puntos coincidentes: el vínculo no se puede calcular"


class VinculoInvalido(ValueError):
    pass


def aplicar(par: dict, p) -> tuple[float, float, float]:
    """H sobre un punto (E, N, EL) del marco de origen -> marco de destino."""
    t = math.radians(par["rotacion_deg"])
    a, b = par["factor_escala"] * math.cos(t), par["factor_escala"] * math.sin(t)
    return (
        par["traslacion_e_m"] + a * p[0] - b * p[1],
        par["traslacion_n_m"] + b * p[0] + a * p[1],
        p[2] + par["delta_h_m"],
    )


def invertir(par: dict) -> dict:
    """Parámetros de la transformación inversa (destino -> origen), exacta salvo redondeo de float."""
    t = math.radians(par["rotacion_deg"])
    k = par["factor_escala"]
    a, b = math.cos(t) / k, -math.sin(t) / k  # k^-1 · R(-θ)
    return {
        "traslacion_e_m": -(a * par["traslacion_e_m"] - b * par["traslacion_n_m"]),
        "traslacion_n_m": -(b * par["traslacion_e_m"] + a * par["traslacion_n_m"]),
        "delta_h_m": -par["delta_h_m"],
        "rotacion_deg": -par["rotacion_deg"],
        "factor_escala": 1.0 / k,
    }


def residuos(par: dict, puntos: list[dict]) -> list[dict]:
    """Residuo de cada punto (destino observado - H(origen)), en mm."""
    out = []
    for q in puntos:
        e, n, h = aplicar(par, q["origen_m"])
        de, dn, dh = (
            1000.0 * (q["destino_m"][0] - e),
            1000.0 * (q["destino_m"][1] - n),
            1000.0 * (q["destino_m"][2] - h),
        )
        out.append(
            {"id": q["id"], "uso": q["uso"], "de_mm": de, "dn_mm": dn, "dh_mm": dh, "d2d_mm": math.hypot(de, dn)}
        )  # fmt: skip
    return out


def _estadisticas(res: list[dict]) -> tuple[dict, dict]:
    aj = [r for r in res if r["uso"] == "AJUSTE"]
    co = [r for r in res if r["uso"] == "COMPROBACION"]
    rms = {
        "ajuste_2d_mm": math.sqrt(sum(r["d2d_mm"] ** 2 for r in aj) / len(aj)),
        "ajuste_h_mm": math.sqrt(sum(r["dh_mm"] ** 2 for r in aj) / len(aj)),
    }
    mx = {
        "ajuste_2d_mm": max(r["d2d_mm"] for r in aj),
        "ajuste_h_mm": max(abs(r["dh_mm"]) for r in aj),
        "comprobacion_2d_mm": max((r["d2d_mm"] for r in co), default=None),
        "comprobacion_h_mm": max((abs(r["dh_mm"]) for r in co), default=None),
    }
    return rms, mx


def ajustar_similitud_2d(puntos: list[dict]) -> dict:
    """Ajusta H con los puntos AJUSTE. Devuelve parametros, residuos (todos los puntos), rms y maximos.

    Rechaza: menos de 3 puntos de AJUSTE, puntos coincidentes o colineales, escala fuera de (0,9; 1,1).
    """
    aj = [q for q in puntos if q["uso"] == "AJUSTE"]
    if len(aj) < 3:
        raise VinculoInvalido(f"El vínculo exige al menos 3 puntos de ajuste (hay {len(aj)})")
    n = len(aj)
    mx = sum(q["origen_m"][0] for q in aj) / n
    my = sum(q["origen_m"][1] for q in aj) / n
    mX = sum(q["destino_m"][0] for q in aj) / n
    mY = sum(q["destino_m"][1] for q in aj) / n
    sxx = syy = sxy = 0.0
    for q in aj:
        x, y = q["origen_m"][0] - mx, q["origen_m"][1] - my
        sxx, syy, sxy = sxx + x * x, syy + y * y, sxy + x * y
    traza, det = sxx + syy, sxx * syy - sxy * sxy
    if traza / n <= _DEGENERADO_ABS:
        raise VinculoInvalido(MENSAJE_COINCIDENTES)
    mitad = traza / 2.0
    disc = math.sqrt(max(mitad * mitad - det, 0.0))
    l1, l2 = mitad + disc, mitad - disc
    if l2 / l1 < _DEGENERADO_REL:
        raise VinculoInvalido(MENSAJE_COLINEALES)
    num_a = num_b = 0.0
    for q in aj:
        x, y = q["origen_m"][0] - mx, q["origen_m"][1] - my
        X, Y = q["destino_m"][0] - mX, q["destino_m"][1] - mY
        num_a += x * X + y * Y
        num_b += x * Y - y * X
    a, b = num_a / traza, num_b / traza
    k = math.hypot(a, b)
    if not (ESCALA_MIN < k < ESCALA_MAX):
        raise VinculoInvalido(MENSAJE_ESCALA)
    par = {
        "traslacion_e_m": mX - (a * mx - b * my),
        "traslacion_n_m": mY - (b * mx + a * my),
        "delta_h_m": sum(q["destino_m"][2] - q["origen_m"][2] for q in aj) / n,
        "rotacion_deg": math.degrees(math.atan2(b, a)),
        "factor_escala": k,
    }
    res = residuos(par, puntos)
    rms, maximos = _estadisticas(res)
    return {"parametros": par, "residuos": res, "rms": rms, "maximos": maximos}


def _envolver_deg(x: float) -> float:
    """Ángulo a (-180, 180]."""
    y = math.fmod(x, 360.0)
    if y <= -180.0:
        y += 360.0
    elif y > 180.0:
        y -= 360.0
    return y


def componer(marco_l: geo.Marco, par: dict) -> geo.Marco:
    """Marco escena -> destino: k' = kH·kL, θ' = θH + θL, origen' = H(origen L), H0' = H0L + Δh."""
    e, n, _ = aplicar(par, (marco_l.e0_m, marco_l.n0_m, marco_l.h0_m))
    return geo.Marco(
        e0_m=e,
        n0_m=n,
        h0_m=marco_l.h0_m + par["delta_h_m"],
        rotacion_deg=_envolver_deg(marco_l.rotacion_deg + par["rotacion_deg"]),
        factor_escala=marco_l.factor_escala * par["factor_escala"],
    )


# tol_abs_mm=1e-6: umbral numérico (redondeo al recalcular residuos), no de ingeniería; no es la tolerancia
# del vínculo (esa viene del marco, con fuente).
def verificar_vinculo(v: dict, tol_abs_mm: float = 1e-6) -> list[str]:
    """Reglas que el esquema no expresa: residuos, RMS y máximos guardados = los recalculados con sus parámetros."""
    errs = []
    nuevo = residuos(v["parametros"], v["puntos"])
    if [r["id"] for r in nuevo] != [r["id"] for r in v["residuos"]]:
        return ["los residuos no corresponden a los puntos (ids u orden distintos)"]
    for r, g in zip(nuevo, v["residuos"], strict=True):
        if (
            any(abs(r[k] - g[k]) > tol_abs_mm for k in ("de_mm", "dn_mm", "dh_mm", "d2d_mm"))
            or r["uso"] != g["uso"]
        ):
            errs.append(f"residuo de {g['id']} no coincide con el recalculado")  # noqa: PERF401
    rms, mx = _estadisticas(nuevo)
    if any(abs(rms[k] - v["rms"][k]) > tol_abs_mm for k in rms):
        errs.append("rms no coincide con el recalculado")
    for k, x in mx.items():
        y = v["maximos"][k]
        if (x is None) != (y is None) or (x is not None and abs(x - y) > tol_abs_mm):
            errs.append(f"máximo {k} no coincide con el recalculado")
    return errs


def dentro_de_tolerancia(v: dict) -> bool:
    """RMS de ajuste y máximos de comprobación dentro de las tolerancias del vínculo."""
    t2, th = v["tolerancias"]["residuo_2d_mm"]["valor"], v["tolerancias"]["residuo_h_mm"]["valor"]
    r, m = v["rms"], v["maximos"]
    if r["ajuste_2d_mm"] > t2 or r["ajuste_h_mm"] > th:
        return False
    if m["comprobacion_2d_mm"] is not None and (
        m["comprobacion_2d_mm"] > t2 or m["comprobacion_h_mm"] > th
    ):
        return False
    return True
