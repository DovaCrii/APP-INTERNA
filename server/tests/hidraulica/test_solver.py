"""T7: método del gradiente global. Oráculos: suma analítica con fluids, balance por nodo,
sumas de caminos, simetría y Hardy Cross escrito en oraculo_hardy_cross.py."""

import math

import fluids.friction as ff
import numpy as np
import pytest
from jej_hidraulica.base import friccion as F
from jej_hidraulica.errores import SinCargaFija
from jej_hidraulica.motor_1d import solver as S

from .oraculo_hardy_cross import cargas_por_arbol, hardy_cross, suma_por_lazo

# Valores FIXTURE de prueba (no son datos de ingeniería reales).
RHO, MU, G = 998.0, 1.0e-3, 9.81
KW = dict(
    rho=RHO,
    mu=MU,
    g=G,
    re_lam_max=2000.0,
    re_turb_min=4000.0,
    tol_colebrook=1e-14,
    max_iter_colebrook=100,
    metodo_transicion=F.COLEBROOK_SIN_INTERPOLAR,  # método H1 (el oráculo usa Colebrook sobre 2000)
)
TOL_Q = 1e-13  # m3/s (declarada en la prueba)
MAX_IT = 100


def ley_de(L, D, eps, K):
    L, D, eps, K = (np.asarray(v, dtype=float) for v in (L, D, eps, K))

    def ley(q):
        p = F.perdida_tuberia(q, L, D, eps, K, **KW)
        return p.h_m, p.dh

    return ley


def resolver(desde, hasta, n, ley, demanda, fijos, hf, tol=TOL_Q, max_iter=MAX_IT):
    return S.resolver(desde, hasta, n, ley, demanda, fijos, hf, tol, max_iter)


def h_oraculo_fluids(q, L, D, eps, K):
    """Pérdida total de un tubo con Colebrook de fluids (oráculo independiente)."""
    v = abs(q) / (math.pi * D**2 / 4.0)
    re = RHO * v * D / MU
    f = 64.0 / re if re <= 2000.0 else ff.Colebrook(re, eps / D)
    return math.copysign((f * L / D + K) * v * v / (2.0 * G), q)


def test_linea_dp_vs_suma_analitica():
    L = [100.0, 250.0, 80.0, 120.0]
    D = [0.10, 0.10, 0.08, 0.08]
    K = [0.0, 0.9, 0.0, 0.2]
    eps = [1.5e-6] * 4
    q = 0.006
    sol = resolver(
        [0, 1, 2, 3], [1, 2, 3, 4], 5, ley_de(L, D, eps, K), [0, 0, 0, 0, q], [0], [130.0]
    )
    assert sol.convergido
    esperado = sum(h_oraculo_fluids(q, L[i], D[i], eps[i], K[i]) for i in range(4))
    dh = 130.0 - sol.h_nodos_m[4]
    assert abs(dh - esperado) / esperado <= 1e-9
    assert np.allclose(sol.q_m3_s, q, rtol=0, atol=1e-12)
    assert sol.residuo_continuidad_m3_s <= TOL_Q


def test_arbol_continuidad_exacta_y_cargas_por_caminos():
    # Raíz 0 (fija). Un tubo está orientado al revés (4 -> 3) a propósito.
    desde = [0, 1, 1, 4, 3, 0]
    hasta = [1, 2, 3, 3, 5, 6]
    L = [200.0, 90.0, 140.0, 60.0, 75.0, 310.0]
    D = [0.15, 0.08, 0.10, 0.063, 0.063, 0.10]
    K = [0.2, 0.0, 0.9, 0.0, 0.5, 0.0]
    eps = [1.5e-6] * 6
    dem = [0.0, 0.0, 0.002, 0.0, 0.0015, 0.001, 0.0025]
    # el nodo 4 solo se conecta por el tubo 4 -> 3: su caudal sale negativo (sentido contrario al tubo)
    ley = ley_de(L, D, eps, K)
    sol = resolver(desde, hasta, 7, ley, dem, [0], [150.0])
    assert sol.convergido
    # continuidad independiente por nodo (entradas - salidas - demanda)
    for n in range(1, 7):
        entra = sum(sol.q_m3_s[p] for p in range(6) if hasta[p] == n)
        sale = sum(sol.q_m3_s[p] for p in range(6) if desde[p] == n)
        assert abs(entra - sale - dem[n]) <= TOL_Q, n
    # cargas: suma de pérdidas a lo largo del camino desde la raíz
    h_ref = cargas_por_arbol(sol.q_m3_s, desde, hasta, 7, lambda q: ley(q)[0], 0, 150.0)
    assert np.allclose(sol.h_nodos_m, h_ref, rtol=0, atol=1e-9)


def test_malla_dos_tubos_iguales_reparten_50_50():
    L, D, eps, K = [180.0, 180.0], [0.1, 0.1], [1.5e-6] * 2, [0.9, 0.9]
    sol = resolver([0, 0], [1, 1], 2, ley_de(L, D, eps, K), [0.0, 0.008], [0], [120.0])
    assert sol.convergido
    q1, q2 = sol.q_m3_s
    assert abs(q1 - q2) <= 1e-12 and abs(q1 + q2 - 0.008) <= TOL_Q
    assert abs(q1 - 0.004) <= 1e-12


def red_asimetrica():
    desde = [0, 1, 2, 0, 4, 5, 1, 2]
    hasta = [1, 2, 3, 4, 5, 3, 4, 5]
    L = [120.0, 90.0, 150.0, 200.0, 110.0, 95.0, 70.0, 130.0]
    D = [0.10, 0.08, 0.08, 0.10, 0.063, 0.08, 0.063, 0.05]
    K = [0.2, 0.9, 0.0, 0.0, 0.5, 0.9, 0.0, 0.2]
    eps = [1.5e-6, 1.5e-6, 4.5e-5, 1.5e-6, 4.5e-5, 1.5e-6, 4.5e-5, 1.5e-6]
    dem = [0.0, 0.0, 0.002, 0.004, 0.0, 0.0015]
    return desde, hasta, ley_de(L, D, eps, K), dem


def test_malla_asimetrica_vs_hardy_cross():
    desde, hasta, ley, dem = red_asimetrica()
    sol = resolver(desde, hasta, 6, ley, dem, [0], [140.0])
    assert sol.convergido
    q_hc, lazos, _ = hardy_cross(desde, hasta, 6, lambda q: ley(q)[0], dem, 0, 1e-15)
    assert len(lazos) == 8 - 6 + 1  # tubos - nodos + 1 lazos independientes
    h = lambda q: ley(q)[0]  # noqa: E731
    tol_lazo = 1e-9  # m (declarada en la prueba)
    assert max(abs(s) for s in suma_por_lazo(sol.q_m3_s, lazos, h)) <= tol_lazo
    assert max(abs(s) for s in suma_por_lazo(q_hc, lazos, h)) <= tol_lazo
    assert np.max(np.abs(sol.q_m3_s - q_hc)) <= 1e-9  # m3/s
    # continuidad por nodo con los caudales del solver
    for n in range(1, 6):
        entra = sum(sol.q_m3_s[p] for p in range(8) if hasta[p] == n)
        sale = sum(sol.q_m3_s[p] for p in range(8) if desde[p] == n)
        assert abs(entra - sale - dem[n]) <= TOL_Q


def test_hardy_cross_sirve_de_control_negativo():
    """Un caudal perturbado debe violar la suma por lazo (el oráculo detecta soluciones malas)."""
    desde, hasta, ley, dem = red_asimetrica()
    sol = resolver(desde, hasta, 6, ley, dem, [0], [140.0])
    _, lazos, _ = hardy_cross(desde, hasta, 6, lambda q: ley(q)[0], dem, 0, 1e-15)
    q_mal = sol.q_m3_s.copy()
    q_mal[6] += 1e-4
    peor = max(abs(s) for s in suma_por_lazo(q_mal, lazos, lambda q: ley(q)[0]))
    assert peor > 1e-3


def test_dos_cargas_fijas_alimentan_la_red():
    # 0 (H=100) --- 1 (demanda) --- 2 (H=95): el caudal viene por ambos extremos
    L, D, eps, K = [100.0, 100.0], [0.1, 0.1], [1.5e-6] * 2, [0.0, 0.0]
    sol = resolver([0, 1], [1, 2], 3, ley_de(L, D, eps, K), [0, 0.004, 0], [0, 2], [100.0, 95.0])
    assert sol.convergido
    assert sol.q_m3_s[0] > 0 > sol.q_m3_s[1] or sol.q_m3_s[0] > sol.q_m3_s[1]
    assert abs(sol.q_m3_s[0] - sol.q_m3_s[1] - 0.004) <= TOL_Q


def test_sin_nodo_de_carga_fija_es_error():
    with pytest.raises(SinCargaFija):
        resolver([0], [1], 2, ley_de([10.0], [0.1], [1e-6], [0.0]), [0, 0.001], [], [])


def test_componente_sin_carga_fija_es_error():
    ley = ley_de([10.0] * 2, [0.1] * 2, [1e-6] * 2, [0.0] * 2)
    with pytest.raises(SinCargaFija):
        resolver([0, 2], [1, 3], 4, ley, [0, 0.001, 0, 0.001], [0], [10.0])


def test_una_iteracion_no_declara_convergencia():
    desde, hasta, ley, dem = red_asimetrica()
    sol = resolver(desde, hasta, 6, ley, dem, [0], [140.0], max_iter=1)
    assert sol.convergido is False and sol.iteraciones == 1


def test_laminar_converge_y_es_exacto():
    # Re << 2000: ley lineal; solución exacta de Hagen-Poiseuille en serie
    L, D = [50.0, 70.0], [0.02, 0.025]
    ley = ley_de(L, D, [1e-6] * 2, [0.0, 0.0])
    q = 2e-5
    sol = resolver([0, 1], [1, 2], 3, ley, [0, 0, q], [0], [10.0])
    esperado = sum(128 * MU * L[i] * q / (math.pi * RHO * G * D[i] ** 4) for i in range(2))
    assert sol.convergido and abs((10.0 - sol.h_nodos_m[2]) - esperado) <= 1e-12 * esperado
