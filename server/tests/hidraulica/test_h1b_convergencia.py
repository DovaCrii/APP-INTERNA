"""H1b T1: reproducción del NO_CONVERGIDO por la discontinuidad de f (método antiguo). Control negativo."""

import numpy as np
import pytest
from jej_hidraulica.base import friccion as F
from jej_hidraulica.motor_1d import solver as S

from .helpers_hid import red_sint
from .oraculo_hardy_cross import hardy_cross, suma_por_lazo

# Valores FIXTURE de prueba (no son datos de ingeniería reales).
KW = dict(rho=998.0, mu=1.0e-3, g=9.81, re_lam_max=2000.0, re_turb_min=4000.0,
          tol_colebrook=1e-14, max_iter_colebrook=100)  # fmt: skip
ANTIGUO = "COLEBROOK_SIN_INTERPOLAR"
HERMITE = "HERMITE_CUBICA_RE"
TOL_Q = 1e-10  # m3/s, FIXTURE de esta prueba
MAX_IT = 100
SEMILLAS = (11, 12, 13)


def correr(r, metodo=ANTIGUO, tol=TOL_Q):
    def ley(q):
        p = F.perdida_tuberia(q, r["L"], r["D"], r["eps"], r["K"], metodo_transicion=metodo, **KW)
        return p.h_m, p.dh

    return S.resolver(
        r["desde"], r["hasta"], r["n_nodos"], ley, r["demanda"], [0], [150.0], tol, MAX_IT
    )


@pytest.mark.parametrize("semilla", SEMILLAS)
def test_metodo_antiguo_no_converge_con_demanda_baja(semilla):
    sol = correr(red_sint(1000, semilla, 1e-4, 5e-4))
    assert sol.convergido is False and sol.iteraciones == MAX_IT


RANGOS = ((1e-4, 5e-4), (1e-3, 2e-2))


@pytest.mark.parametrize("rango", RANGOS, ids=lambda r: f"{r[0]:g}-{r[1]:g}")
@pytest.mark.parametrize("semilla", SEMILLAS)
def test_hermite_converge_con_las_tres_semillas_y_dos_rangos_de_demanda(semilla, rango):
    r = red_sint(1000, semilla, *rango)
    sol = correr(r, HERMITE)
    assert sol.convergido is True and sol.iteraciones <= MAX_IT
    assert sol.ultimo_dq_m3_s <= TOL_Q
    assert sol.residuo_continuidad_m3_s <= 1e-9
    if rango[1] <= 5e-4:  # el caso de demanda baja tiene tubos en la banda de transición
        p = F.perdida_tuberia(
            sol.q_m3_s, r["L"], r["D"], r["eps"], r["K"], metodo_transicion=HERMITE, **KW
        )
        assert int(np.sum(p.regimen == F.TRANSICION)) > 0


def test_hermite_malla_pequena_con_re_en_la_banda_vs_hardy_cross():
    # Malla de 6 nodos y 8 tubos (3 lazos); FIXTURE sintético. Nodo 0 = carga fija.
    desde = [0, 1, 2, 0, 1, 3, 4, 2]
    hasta = [1, 2, 3, 3, 4, 4, 5, 5]
    n = len(desde)
    L = np.array([80.0, 120.0, 60.0, 150.0, 90.0, 70.0, 110.0, 130.0])
    D = np.full(n, 0.08)
    eps = np.full(n, 1.5e-6)
    K = np.array([0.5, 0.0, 0.9, 0.2, 0.0, 0.5, 0.0, 0.3])
    dem = np.array([0.0, 0.0, 2.0e-4, 1.5e-4, 1.0e-4, 2.5e-4])

    def h_fn(q):
        return F.perdida_tuberia(q, L, D, eps, K, metodo_transicion=HERMITE, **KW).h_m

    def ley(q):
        p = F.perdida_tuberia(q, L, D, eps, K, metodo_transicion=HERMITE, **KW)
        return p.h_m, p.dh

    sol = S.resolver(desde, hasta, 6, ley, dem, [0], [100.0], 1e-12, MAX_IT)
    assert sol.convergido
    p = F.perdida_tuberia(sol.q_m3_s, L, D, eps, K, metodo_transicion=HERMITE, **KW)
    assert int(np.sum(p.regimen == F.TRANSICION)) >= 3  # el oráculo debe ejercitar la banda
    q_hc, lazos, _ = hardy_cross(desde, hasta, 6, h_fn, dem, 0, 1e-15)
    assert len(lazos) == 3
    assert np.max(np.abs(sol.q_m3_s - q_hc)) <= 1e-9
    assert max(abs(x) for x in suma_por_lazo(sol.q_m3_s, lazos, h_fn)) <= 1e-9


@pytest.mark.parametrize("semilla", SEMILLAS)
def test_control_negativo_el_metodo_antiguo_sigue_no_convergido_con_la_misma_red(semilla):
    r = red_sint(1000, semilla, 1e-4, 5e-4)
    assert correr(r, ANTIGUO).convergido is False
    assert correr(r, HERMITE).convergido is True
