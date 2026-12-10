"""H1b T1: reproducción del NO_CONVERGIDO por la discontinuidad de f (método antiguo). Control negativo."""

import pytest
from jej_hidraulica.base import friccion as F
from jej_hidraulica.motor_1d import solver as S

from .helpers_hid import red_sint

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
