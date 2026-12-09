"""geo-core (Python, referencia). Aritmética de marcos; NO valida EPSG ni datum.

Marcos:
  G (GLB): Y-up, mm, relativo al origen local.   g = (gx, gy, gz)
  S (escena): Z-up, mm, mismo origen.            S(g) = (gx, -gz, gy);  G(s) = (sx, sz, -sy)
  U (proyectado): m (E, N, EL) con Marco {E0, N0, H0, theta, k}:
      E  = E0 + k*(c*sx - s*sy)/1000
      N  = N0 + k*(s*sx + c*sy)/1000
      EL = H0 + sz/1000            (la cota NO se escala)
El significado físico de k (cuadrícula vs terreno) depende de C-15 y no se decide aquí.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

Vec3 = tuple[float, float, float]

RTC_RADIO_MAX_MM = 262143.0


@dataclass(frozen=True)
class Marco:
    e0_m: float
    n0_m: float
    h0_m: float
    rotacion_deg: float
    factor_escala: float


def _cs(m: Marco) -> tuple[float, float]:
    t = math.radians(m.rotacion_deg)
    return math.cos(t), math.sin(t)


def glb_a_escena(g: Vec3) -> Vec3:
    return (float(g[0]), -float(g[2]), float(g[1]))


def escena_a_glb(s: Vec3) -> Vec3:
    return (float(s[0]), float(s[2]), -float(s[1]))


def escena_a_proyectado(s: Vec3, m: Marco) -> Vec3:
    c, sn = _cs(m)
    sx, sy, sz = (float(v) for v in s)
    e = m.e0_m + m.factor_escala * (c * sx - sn * sy) / 1000.0
    n = m.n0_m + m.factor_escala * (sn * sx + c * sy) / 1000.0
    el = m.h0_m + sz / 1000.0
    return (e, n, el)


def proyectado_a_escena(u: Vec3, m: Marco) -> Vec3:
    c, sn = _cs(m)
    de = float(u[0]) - m.e0_m
    dn = float(u[1]) - m.n0_m
    dh = float(u[2]) - m.h0_m
    sx = 1000.0 * (c * de + sn * dn) / m.factor_escala
    sy = 1000.0 * (-sn * de + c * dn) / m.factor_escala
    return (sx, sy, 1000.0 * dh)


def glb_a_proyectado(g: Vec3, m: Marco) -> Vec3:
    return escena_a_proyectado(glb_a_escena(g), m)


def proyectado_a_glb(u: Vec3, m: Marco) -> Vec3:
    return escena_a_glb(proyectado_a_escena(u, m))


def escena_a_proyectado_lote(s: np.ndarray, m: Marco) -> np.ndarray:
    s = np.asarray(s, dtype=np.float64)
    c, sn = _cs(m)
    out = np.empty_like(s)
    out[:, 0] = m.e0_m + m.factor_escala * (c * s[:, 0] - sn * s[:, 1]) / 1000.0
    out[:, 1] = m.n0_m + m.factor_escala * (sn * s[:, 0] + c * s[:, 1]) / 1000.0
    out[:, 2] = m.h0_m + s[:, 2] / 1000.0
    return out


def a_rtc_float32(s: np.ndarray, centro_mm: Vec3) -> np.ndarray:
    """Resta el centro en float64 y recién entonces baja a float32."""
    s = np.asarray(s, dtype=np.float64)
    c = np.asarray(centro_mm, dtype=np.float64)
    return (s - c).astype(np.float32)


def cota_error_float32_mm(max_abs_mm: float) -> float:
    """Media ulp de float32 en |x| = max_abs_mm: para |x| en [2^k, 2^(k+1)) -> 2^(k-24) mm.

    Si |x| < 1 se usa 2^-24.
    """
    x = abs(float(max_abs_mm))
    if x < 1.0:
        return 2.0**-24
    k = math.floor(math.log2(x))
    return 2.0 ** (k - 24)


def rtc_dentro_de_presupuesto(max_abs_mm: float, presupuesto_mm: float = 0.01) -> bool:
    return cota_error_float32_mm(max_abs_mm) <= presupuesto_mm


def marco_desde_georeference(geo: dict) -> Marco:
    o = geo["origen"]
    return Marco(
        e0_m=float(o["e_m"]),
        n0_m=float(o["n_m"]),
        h0_m=float(o["el_m"]),
        rotacion_deg=float(geo["rotacion_deg"]),
        factor_escala=float(geo["factor_escala"]),
    )
