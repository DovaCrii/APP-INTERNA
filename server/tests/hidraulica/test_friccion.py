"""T5: fricción (laminar, Colebrook por Newton, régimen). Oráculo: fluids (MIT) solo en pruebas."""

import math
import warnings

import fluids.friction as ff
import numpy as np
import pytest
from jej_hidraulica.base import friccion as F
from jej_hidraulica.errores import CasoInvalido

# Valores FIXTURE de prueba (no son datos de ingeniería reales).
RHO_FX, MU_FX, G_FX = 998.0, 1.0e-3, 9.81
LIM_LAM_FX, LIM_TURB_FX = 2000.0, 4000.0
TOL_CB_FX, IT_CB_FX = 1e-14, 100
KW = dict(
    rho=RHO_FX,
    mu=MU_FX,
    g=G_FX,
    re_lam_max=LIM_LAM_FX,
    re_turb_min=LIM_TURB_FX,
    tol_colebrook=TOL_CB_FX,
    max_iter_colebrook=IT_CB_FX,
)
RE_GRILLA = np.logspace(math.log10(4e3), 8, 40)
ED_GRILLA = np.logspace(-6, math.log10(5e-2), 30)


def test_colebrook_newton_vs_fluids_en_grilla():
    peor = 0.0
    with warnings.catch_warnings():
        warnings.simplefilter(
            "ignore", RuntimeWarning
        )  # desbordes internos de fluids (usa respaldo numérico)
        for re in RE_GRILLA:
            f, ok, _ = F.f_colebrook(np.full_like(ED_GRILLA, re), ED_GRILLA, TOL_CB_FX, IT_CB_FX)
            assert ok
            ref = np.array([ff.Colebrook(float(re), float(e)) for e in ED_GRILLA])
            peor = max(peor, float(np.max(np.abs(f - ref) / ref)))
    assert peor <= 1e-9, peor


def test_colebrook_no_convergido_con_una_iteracion():
    _, ok, it = F.f_colebrook(1e5, 1e-3, TOL_CB_FX, 1)
    assert ok is False and it == 1


def test_colebrook_rechaza_re_no_positivo():
    with pytest.raises(CasoInvalido):
        F.f_colebrook(0.0, 1e-3, TOL_CB_FX, IT_CB_FX)


def test_swamee_jain_dentro_de_cota_medida():
    """NV: la cota publicada (~1 %, rango 5e3<=Re<=1e8, 1e-6<=e/D<=5e-2) se cita en el docstring de
    fluids y en Winning y Coole (2013) y NO se verificó contra el artículo original. Cota usada:
    la medida en esta grilla (máx. 2,82 %) con margen -> 3 %. Solo informativa: SJ no es resultado."""
    peor = 0.0
    for re in RE_GRILLA[RE_GRILLA >= 5e3]:
        f_cb, _, _ = F.f_colebrook(np.full_like(ED_GRILLA, re), ED_GRILLA, TOL_CB_FX, IT_CB_FX)
        f_sj = F.f_swamee_jain(re, ED_GRILLA)
        peor = max(peor, float(np.max(np.abs(f_sj - f_cb) / f_cb)))
    assert peor <= 0.03, peor


def test_laminar_vs_hagen_poiseuille():
    L, D = 37.5, 0.08
    for q in (1e-7, 1e-6, 5e-5, 1e-4):
        p = F.perdida_tuberia(q, L, D, 1.5e-6, 0.0, **KW)
        assert p.regimen[0] == F.LAMINAR
        dp = RHO_FX * G_FX * float(p.h_friccion_m[0])
        hp = 128.0 * MU_FX * L * q / (math.pi * D**4)
        assert abs(dp - hp) / hp <= 1e-12
        assert abs(float(p.f[0]) - 64.0 / float(p.re[0])) <= 1e-12 * 64.0 / float(p.re[0])


def test_turbulento_vs_darcy_con_colebrook_de_fluids():
    L, D, eps = 120.0, 0.128, 1.5e-6
    for q in (5e-3, 2e-2, 1e-1):
        p = F.perdida_tuberia(q, L, D, eps, 0.0, **KW)
        v = q / (math.pi * D**2 / 4.0)
        re = RHO_FX * v * D / MU_FX
        h = ff.Colebrook(re, eps / D) * L / D * v * v / (2.0 * G_FX)
        assert p.regimen[0] == F.TURBULENTO
        assert abs(float(p.h_friccion_m[0]) - h) / h <= 1e-9


def test_perdida_local_k_v2_2g():
    D, q, K = 0.08, 4e-3, 0.9
    p = F.perdida_tuberia(q, 10.0, D, 1.5e-6, K, **KW)
    v = q / (math.pi * D**2 / 4.0)
    assert abs(float(p.h_local_m[0]) - K * v * v / (2.0 * G_FX)) <= 1e-12


@pytest.mark.parametrize("q", [2e-5, 1.5e-4, 2.2e-4, 3e-4, 4e-3, 6e-2])
def test_derivada_analitica_vs_diferencias_finitas(q):
    """dh/dQ debe coincidir con la derivada numérica en laminar, transición y turbulento."""
    args = (60.0, 0.08, 1.5e-6, 0.5)
    p = F.perdida_tuberia(q, *args, **KW)
    dq = q * 1e-6
    hp = F.perdida_tuberia(q + dq, *args, **KW).h_m
    hm = F.perdida_tuberia(q - dq, *args, **KW).h_m
    num = (float(hp[0]) - float(hm[0])) / (2 * dq)
    assert abs(float(p.dh[0]) - num) / num <= 1e-5


def test_simetria_de_signo():
    a = F.perdida_tuberia(3e-3, 10.0, 0.08, 1.5e-6, 0.5, **KW)
    b = F.perdida_tuberia(-3e-3, 10.0, 0.08, 1.5e-6, 0.5, **KW)
    assert float(b.h_m[0]) == -float(a.h_m[0]) and float(b.dh[0]) == float(a.dh[0])


def test_caudal_cero_es_laminar_con_pendiente_finita():
    p = F.perdida_tuberia(0.0, 10.0, 0.08, 1.5e-6, 0.5, **KW)
    assert float(p.h_m[0]) == 0.0 and float(p.dh[0]) > 0.0 and p.regimen[0] == F.LAMINAR


def test_clasificacion_de_regimen_y_advertencia_de_transicion():
    re = np.array([100.0, 2000.0, 3000.0, 4000.0, 9e4])
    reg = F.clasificar(re, LIM_LAM_FX, LIM_TURB_FX)
    assert list(reg) == ["LAMINAR", "LAMINAR", "TRANSICION", "TURBULENTO", "TURBULENTO"]
    adv = F.advertencias_transicion(["a", "b", "c", "d", "e"], re, reg)
    assert [m.ref for m in adv] == ["c"]
    assert adv[0].codigo == "REGIMEN_TRANSICION" and "Colebrook" in adv[0].mensaje


def test_transicion_usa_colebrook_y_lo_declara():
    # q elegido para Re ~ 3000 en D = 0,08 m
    q = 3000.0 * MU_FX * math.pi * 0.08 / (4.0 * RHO_FX)
    p = F.perdida_tuberia(q, 10.0, 0.08, 1.5e-6, 0.0, **KW)
    assert p.regimen[0] == F.TRANSICION
    assert abs(float(p.f[0]) - ff.Colebrook(float(p.re[0]), 1.5e-6 / 0.08)) <= 1e-9
    assert len(F.advertencias_transicion(["t"], p.re, p.regimen)) == 1


def test_limites_no_declarados_dan_no_evaluado():
    assert list(F.clasificar(np.array([1e3, 1e5]), None, LIM_TURB_FX)) == ["NO_EVALUADO"] * 2
    assert list(F.clasificar(np.array([1e3]), LIM_LAM_FX, None)) == ["NO_EVALUADO"]
    m = F.motivo_limites(None, None)
    assert m is not None and m.codigo == "LIMITES_REGIMEN_NO_DECLARADOS"
    assert F.motivo_limites(LIM_LAM_FX, LIM_TURB_FX) is None
    kw = {**KW, "re_lam_max": None}
    with pytest.raises(CasoInvalido):
        F.perdida_tuberia(1e-3, 10.0, 0.08, 1.5e-6, 0.0, **kw)


def test_limites_invertidos_son_invalidos():
    with pytest.raises(CasoInvalido):
        F.clasificar(np.array([1.0]), 4000.0, 2000.0)
