"""Método del gradiente global (Todini y Pilati, 1988) con matrices dispersas de SciPy.

Referencia: Todini, E., Pilati, S. (1988), "A gradient algorithm for the analysis of pipe networks",
en Computer Applications in Water Supply, Wiley, pp. 1-20. Implementación propia (no usa WNTR ni EPANET).

Convención: tubo p de `desde` i a `hasta` j; Q > 0 va de i a j; h_p(Q) = H_i - H_j. Demanda > 0 = consumo.
Ecuaciones (A = incidencia, A[p,i] = +1, A[p,j] = -1; H_u incógnitas, H_f fijas):
  F1: h(Q) - A_u H_u - A_f H_f = 0        F2: A_u^T Q + d = 0
Newton con D = diag(dh/dQ):  (A_u^T D^-1 A_u) H_u = -d - A_u^T Q + A_u^T D^-1 h - A_u^T D^-1 A_f H_f
y luego Q_nuevo = Q - D^-1 (h - A H). Arranque Q0 = 0 (punto de partida del algoritmo, no un dato de
ingeniería: la ley de pérdida debe tener pendiente finita en Q = 0, como la laminar de Hagen-Poiseuille).
Convergencia: max |Q_nuevo - Q| <= tolerancia declarada (m3/s) dentro del máximo de iteraciones declarado.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy import sparse
from scipy.sparse import csgraph
from scipy.sparse.linalg import spsolve

from jej_hidraulica.errores import CasoInvalido, SinCargaFija

LeyPerdida = Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]]


@dataclass(frozen=True)
class Solucion:
    q_m3_s: np.ndarray
    h_nodos_m: np.ndarray
    convergido: bool
    iteraciones: int
    ultimo_dq_m3_s: float
    residuo_continuidad_m3_s: float  # max |A_u^T Q + d| en nodos libres
    residuo_energia_m: float  # max |h(Q) - (H_i - H_j)| en los tubos


def resolver(
    desde,
    hasta,
    n_nodos: int,
    ley: LeyPerdida,
    demanda_m3_s,
    nodos_fijos,
    h_fijas_m,
    tolerancia_m3_s: float,
    max_iter: int,
) -> Solucion:
    desde = np.asarray(desde, dtype=int)
    hasta = np.asarray(hasta, dtype=int)
    demanda = np.asarray(demanda_m3_s, dtype=float)
    fijos = np.asarray(nodos_fijos, dtype=int)
    h_f = np.asarray(h_fijas_m, dtype=float)
    n_p = desde.size
    if fijos.size == 0:
        raise SinCargaFija("la red no tiene ningún nodo de carga fija")
    if np.unique(fijos).size != fijos.size:
        raise CasoInvalido("nodo de carga fija repetido")
    # cada componente conexa necesita al menos un nodo de carga fija
    ady = sparse.coo_matrix((np.ones(n_p), (desde, hasta)), shape=(n_nodos, n_nodos))
    n_comp, etiqueta = csgraph.connected_components(ady, directed=False)
    con_fijo = np.zeros(n_comp, dtype=bool)
    con_fijo[etiqueta[fijos]] = True
    if not con_fijo.all():
        raise SinCargaFija("hay nodos sin camino a ningún nodo de carga fija")

    es_fijo = np.zeros(n_nodos, dtype=bool)
    es_fijo[fijos] = True
    libres = np.flatnonzero(~es_fijo)
    pos_libre = -np.ones(n_nodos, dtype=int)
    pos_libre[libres] = np.arange(libres.size)
    h_nodos = np.zeros(n_nodos)
    h_nodos[fijos] = h_f

    filas = np.arange(n_p)
    # A completa (n_p x n_nodos) y partes libre/fija
    a_full = sparse.csr_matrix(
        (np.r_[np.ones(n_p), -np.ones(n_p)], (np.r_[filas, filas], np.r_[desde, hasta])),
        shape=(n_p, n_nodos),
    )
    a_u = a_full[:, libres].tocsr()
    a_f = a_full[:, fijos].tocsr()
    d_u = demanda[libres]

    q = np.zeros(n_p)
    convergido = False
    ultimo_dq = float("inf")
    iteraciones = 0
    for paso in range(1, int(max_iter) + 1):
        iteraciones = paso
        h, dh = ley(q)
        if not (np.all(np.isfinite(h)) and np.all(np.isfinite(dh)) and np.all(dh > 0.0)):
            break
        inv = 1.0 / dh
        m = (a_u.T @ sparse.diags(inv) @ a_u).tocsc()
        rhs = -d_u - a_u.T @ q + a_u.T @ (inv * h) - a_u.T @ (inv * (a_f @ h_f))
        if libres.size:
            h_nodos[libres] = spsolve(m, rhs)
        q_nuevo = q - inv * (h - a_full @ h_nodos)
        ultimo_dq = float(np.max(np.abs(q_nuevo - q))) if n_p else 0.0
        q = q_nuevo
        if not np.all(np.isfinite(q)):
            break
        if ultimo_dq <= tolerancia_m3_s:
            convergido = True
            break
    h, _ = ley(q)
    r_cont = a_u.T @ q + d_u
    r_ener = h - a_full @ h_nodos
    return Solucion(
        q_m3_s=q,
        h_nodos_m=h_nodos,
        convergido=convergido,
        iteraciones=iteraciones,
        ultimo_dq_m3_s=ultimo_dq,
        residuo_continuidad_m3_s=float(np.max(np.abs(r_cont))) if r_cont.size else 0.0,
        residuo_energia_m=float(np.max(np.abs(r_ener))) if n_p else 0.0,
    )
