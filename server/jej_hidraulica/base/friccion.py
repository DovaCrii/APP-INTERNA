"""Fricción de Darcy-Weisbach: laminar, Colebrook-White (Newton) y clasificación de régimen.

Solo Darcy-Weisbach con Colebrook-White; sin Hazen-Williams (ADR 0025). Ningún valor de ingeniería
por defecto: densidad, viscosidad, g, rugosidad, límites de régimen, tolerancia y máximo de
iteraciones llegan como argumentos con procedencia declarada. Las constantes que aparecen son
parte de las ecuaciones citadas (pi, 64, 128, 8, 3.7, 2.51, 5.74) y no son datos de ingeniería.

Ecuaciones:
- Darcy-Weisbach: h_f = f (L/D) v^2/(2 g), con v = 4 Q/(pi D^2); en caudal: h_f = f 8 L Q^2/(pi^2 g D^5).
- Hagen-Poiseuille (laminar): f = 64/Re  =>  h_f = 128 mu L Q/(pi rho g D^4).
- Colebrook-White (Colebrook, C.F. (1939), J. Inst. Civil Eng. 11(4):133-156):
  1/sqrt(f) = -2 log10( (eps/D)/3.7 + 2.51/(Re sqrt(f)) ), resuelta por Newton sobre x = 1/sqrt(f).
- Swamee-Jain (1976), solo semilla e informativo: f = 0.25/[log10(eps/(3.7 D) + 5.74/Re^0.9)]^2.
  Swamee, P.K., Jain, A.K. (1976), J. Hydraulics Div. ASCE 102(HY5):657-664.
- Pérdida local: h_m = K v^2/(2 g) = K 8 Q^2/(pi^2 g D^4).

En la zona de transición (Re_laminar_max < Re < Re_turbulento_min) se usa Colebrook-White y se
emite una ADVERTENCIA explícita: la fórmula nunca cambia en silencio.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from jej_hidraulica.base.valores import Motivo
from jej_hidraulica.errores import CasoInvalido

_LN10 = math.log(10.0)

LAMINAR = "LAMINAR"
TRANSICION = "TRANSICION"
TURBULENTO = "TURBULENTO"
NO_EVALUADO = "NO_EVALUADO"


def reynolds_caudal(rho, q_abs, d, mu):
    """Re = rho v D / mu con v = 4 Q/(pi D^2)."""
    return 4.0 * rho * np.asarray(q_abs, dtype=float) / (math.pi * d * mu)


def f_laminar(re):
    """Hagen-Poiseuille: f = 64/Re."""
    return 64.0 / np.asarray(re, dtype=float)


def f_swamee_jain(re, er):
    """Explícita de Swamee-Jain (1976). Solo semilla/informativa, nunca resultado."""
    re = np.asarray(re, dtype=float)
    return 0.25 / np.log10(np.asarray(er, dtype=float) / 3.7 + 5.74 / re**0.9) ** 2


def f_colebrook(re, er, tol: float, max_iter: int):
    """Colebrook-White por Newton sobre x = 1/sqrt(f). Devuelve (f, convergido, iteraciones).

    `tol` es la tolerancia relativa sobre x y `max_iter` el máximo de iteraciones: ambos declarados.
    """
    re, er = np.broadcast_arrays(np.asarray(re, dtype=float), np.asarray(er, dtype=float))
    if np.any(re <= 0):
        raise CasoInvalido("Colebrook requiere Re > 0")
    x = 1.0 / np.sqrt(f_swamee_jain(re, er))
    convergido = False
    iteraciones = 0
    for paso_n in range(1, int(max_iter) + 1):
        iteraciones = paso_n
        u = er / 3.7 + 2.51 * x / re
        fx = x + 2.0 * np.log10(u)
        dfx = 1.0 + (2.0 / _LN10) * (2.51 / re) / u
        paso = fx / dfx
        x = x - paso
        if np.all(np.abs(paso) <= tol * np.abs(x)):
            convergido = True
            break
    return 1.0 / (x * x), convergido, iteraciones


def clasificar(re, re_lam_max: float | None, re_turb_min: float | None):
    """Régimen por Re con límites declarados. Sin límites -> NO_EVALUADO (no se asume 2000/4000)."""
    re = np.asarray(re, dtype=float)
    if re_lam_max is None or re_turb_min is None:
        return np.full(re.shape, NO_EVALUADO, dtype="<U11")
    if re_lam_max > re_turb_min:
        raise CasoInvalido("re_laminar_max debe ser <= re_turbulento_min")
    out = np.full(re.shape, TRANSICION, dtype="<U11")
    out[re <= re_lam_max] = LAMINAR
    out[re >= re_turb_min] = TURBULENTO
    return out


def motivo_limites(re_lam_max, re_turb_min, ref: str = "parametros") -> Motivo | None:
    if re_lam_max is None or re_turb_min is None:
        return Motivo(
            "LIMITES_REGIMEN_NO_DECLARADOS",
            ref,
            "faltan re_laminar_max y/o re_turbulento_min; no se asume ningún límite de régimen",
        )
    return None


def advertencias_transicion(refs, re, regimen) -> list[Motivo]:
    """Una ADVERTENCIA por tramo en transición, indicando la fórmula usada."""
    out = []
    for ref, r, g in zip(refs, np.atleast_1d(re), np.atleast_1d(regimen), strict=True):
        if g == TRANSICION:
            out.append(
                Motivo(
                    "REGIMEN_TRANSICION",
                    str(ref),
                    f"Re={float(r):.6g} en zona de transición; se usa Colebrook-White (fórmula turbulenta)"
                    " sin interpolación: resultado de menor confianza",
                )
            )
    return out


@dataclass(frozen=True)
class Perdida:
    """Pérdida de carga por tubo (vectorizada). h con signo de Q; dh = dh/dQ > 0."""

    h_m: np.ndarray
    dh: np.ndarray
    h_friccion_m: np.ndarray
    h_local_m: np.ndarray
    f: np.ndarray
    re: np.ndarray
    regimen: np.ndarray
    colebrook_convergido: bool


def perdida_tuberia(
    q,
    longitud_m,
    d_m,
    eps_m,
    k_total,
    *,
    rho,
    mu,
    g,
    re_lam_max,
    re_turb_min,
    tol_colebrook,
    max_iter_colebrook,
) -> Perdida:
    """Pérdida de carga Darcy-Weisbach + local para cada tubo; todas las entradas son datos declarados."""
    q, L, D, eps, K = np.broadcast_arrays(
        *(np.atleast_1d(np.asarray(v, dtype=float)) for v in (q, longitud_m, d_m, eps_m, k_total))
    )
    qa = np.abs(q)
    re = reynolds_caudal(rho, qa, D, mu)
    regimen = clasificar(re, re_lam_max, re_turb_min)
    if np.any(regimen == NO_EVALUADO):
        raise CasoInvalido("perdida_tuberia requiere límites de régimen declarados")
    lam = re <= re_lam_max
    # Laminar (Hagen-Poiseuille): lineal en Q, pendiente constante (también en Q = 0).
    a_lam = 128.0 * mu * L / (math.pi * rho * g * D**4)
    h_f = a_lam * q
    dh_f = a_lam.copy()
    f = np.full(q.shape, np.nan)  # f en Q = 0 no está definido
    with np.errstate(
        over="ignore"
    ):  # Re denormal: f -> inf solo en el informe (h usa la forma lineal)
        f[lam & (re > 0)] = 64.0 / re[lam & (re > 0)]
    convergido = True
    turb = ~lam
    if np.any(turb):
        re_t = re[turb]
        f_t, convergido, _ = f_colebrook(re_t, (eps / D)[turb], tol_colebrook, max_iter_colebrook)
        c_f = 8.0 * L[turb] / (math.pi**2 * g * D[turb] ** 5)
        er_t = (eps / D)[turb]
        x = 1.0 / np.sqrt(f_t)
        u = er_t / 3.7 + 2.51 * x / re_t
        f_x = 1.0 + (2.0 / _LN10) * (2.51 / re_t) / u
        f_re = (2.0 / _LN10) * (-2.51 * x / re_t**2) / u
        re_dfdre = 2.0 * x**-3 * (f_re / f_x) * re_t  # Re * df/dRe (derivada implícita)
        f[turb] = f_t
        h_f[turb] = c_f * f_t * q[turb] * qa[turb]
        dh_f[turb] = c_f * qa[turb] * (2.0 * f_t + re_dfdre)
    c_m = 8.0 / (math.pi**2 * g * D**4)
    h_m = K * c_m * q * qa
    dh_m = 2.0 * K * c_m * qa
    return Perdida(
        h_m=h_f + h_m,
        dh=dh_f + dh_m,
        h_friccion_m=h_f,
        h_local_m=h_m,
        f=f,
        re=re,
        regimen=regimen,
        colebrook_convergido=bool(convergido),
    )
