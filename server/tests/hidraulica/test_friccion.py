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
    metodo_transicion=F.COLEBROOK_SIN_INTERPOLAR,  # método H1: estas pruebas fijan Colebrook en la banda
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
    adv = F.advertencias_transicion(["a", "b", "c", "d", "e"], re, reg, F.COLEBROOK_SIN_INTERPOLAR)
    assert [m.ref for m in adv] == ["c"]
    assert adv[0].codigo == "REGIMEN_TRANSICION" and "Colebrook" in adv[0].mensaje
    assert "COLEBROOK_SIN_INTERPOLAR" in adv[0].mensaje


def test_advertencia_de_transicion_nombra_el_metodo_hermite():
    re = np.array([3000.0])
    reg = F.clasificar(re, LIM_LAM_FX, LIM_TURB_FX)
    adv = F.advertencias_transicion(["t"], re, reg, F.HERMITE_CUBICA_RE)
    assert "HERMITE_CUBICA_RE" in adv[0].mensaje and "Hermite" in adv[0].mensaje
    assert "no modela la física" in adv[0].mensaje


def test_metodo_de_transicion_es_obligatorio_y_desconocido_es_invalido():
    kw = {k: v for k, v in KW.items() if k != "metodo_transicion"}
    with pytest.raises(TypeError):
        F.perdida_tuberia(1e-3, 10.0, 0.08, 1.5e-6, 0.0, **kw)
    with pytest.raises(CasoInvalido):
        F.perdida_tuberia(1e-3, 10.0, 0.08, 1.5e-6, 0.0, **{**kw, "metodo_transicion": "OTRO"})
    with pytest.raises(CasoInvalido):
        F.advertencias_transicion(["t"], np.array([3e3]), np.array(["TRANSICION"]), "OTRO")


def test_transicion_colebrook_sin_interpolar_usa_colebrook_y_lo_declara():
    # q elegido para Re ~ 3000 en D = 0,08 m
    q = 3000.0 * MU_FX * math.pi * 0.08 / (4.0 * RHO_FX)
    p = F.perdida_tuberia(q, 10.0, 0.08, 1.5e-6, 0.0, **KW)
    assert p.regimen[0] == F.TRANSICION
    assert abs(float(p.f[0]) - ff.Colebrook(float(p.re[0]), 1.5e-6 / 0.08)) <= 1e-9
    assert len(F.advertencias_transicion(["t"], p.re, p.regimen, KW["metodo_transicion"])) == 1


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


# ---------------------------------------------------------------------------------------------
# H1b: HERMITE_CUBICA_RE (ADR 0026). Valores FIXTURE de prueba; ninguno es dato de ingeniería.
# ---------------------------------------------------------------------------------------------
KW_H = {**KW, "metodo_transicion": F.HERMITE_CUBICA_RE}
D_H = 0.08


def _q_de_re(re, d=D_H):
    return re * MU_FX * math.pi * d / (4.0 * RHO_FX)


def _f_en(re, er, kw=KW_H):
    p = F.perdida_tuberia(_q_de_re(re), 10.0, D_H, er * D_H, 0.0, **kw)
    return float(p.f[0])


def _pendiente_unilateral(re0, er, signo, kw=KW_H, paso=0.1):
    """df/dRe en re0 con diferencias de 3 puntos hacia el lado `signo` (orden 2)."""
    f0, f1, f2 = (_f_en(re0 + signo * k * paso, er, kw) for k in (0, 1, 2))
    return signo * (-3.0 * f0 + 4.0 * f1 - f2) / (2.0 * paso)


def test_hermite_f_continua_en_re_laminar_max():
    for er in (1e-6, 1e-4, 1e-2, 5e-2):
        f_lam = _f_en(LIM_LAM_FX, er)  # rama laminar (Re <= re_lam)
        f_hm = _f_en(LIM_LAM_FX * (1.0 + 1e-13), er)  # primer punto de la banda
        assert abs(f_hm - f_lam) / f_lam <= 1e-12
        assert abs(f_lam - 64.0 / LIM_LAM_FX) <= 1e-15


def test_hermite_f_continua_en_re_turbulento_min_vs_fluids():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for er in np.logspace(-6, math.log10(5e-2), 12):
            f_hm, _, _ = F.f_transicion_hermite(
                np.array([LIM_TURB_FX * (1.0 - 1e-13)]),
                er,
                LIM_LAM_FX,
                LIM_TURB_FX,
                TOL_CB_FX,
                IT_CB_FX,
            )
            ref = ff.Colebrook(LIM_TURB_FX, float(er))
            assert abs(float(f_hm[0]) - ref) / ref <= 1e-9
            assert abs(_f_en(LIM_TURB_FX, float(er)) - ref) / ref <= 1e-9  # rama turbulenta


def test_hermite_pendientes_a_ambos_lados_de_cada_limite():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for er in (1e-6, 1e-4, 1e-3, 1e-2, 5e-2):
            # en Re_lam: laminar (-64/Re^2) vs banda
            d_lam = -64.0 / LIM_LAM_FX**2
            izq = _pendiente_unilateral(LIM_LAM_FX, er, -1)
            der = _pendiente_unilateral(LIM_LAM_FX, er, +1)
            assert abs(izq - d_lam) / abs(d_lam) <= 1e-6
            assert abs(der - d_lam) / abs(d_lam) <= 1e-6
            # en Re_turb: banda vs Colebrook de fluids (derivada numérica central, independiente)
            h = LIM_TURB_FX * 1e-5
            ref = (ff.Colebrook(LIM_TURB_FX + h, er) - ff.Colebrook(LIM_TURB_FX - h, er)) / (
                2.0 * h
            )
            izq = _pendiente_unilateral(LIM_TURB_FX, er, -1)
            der = _pendiente_unilateral(LIM_TURB_FX, er, +1)
            assert abs(izq - ref) / abs(ref) <= 1e-6, (er, izq, ref)
            assert abs(der - ref) / abs(ref) <= 1e-6, (er, der, ref)


def test_hermite_dh_positiva_en_toda_la_banda():
    re = np.linspace(LIM_LAM_FX, LIM_TURB_FX, 400)
    for er in np.logspace(-6, math.log10(5e-2), 30):
        p = F.perdida_tuberia(_q_de_re(re), 10.0, D_H, er * D_H, 0.0, **KW_H)
        assert np.all(np.isfinite(p.h_m)) and np.all(p.dh > 0.0), er
        assert np.all(np.diff(p.h_m) > 0.0), er  # h(Q) estrictamente creciente


@pytest.mark.parametrize("re", [2000.0 * 1.0001, 2300.0, 3000.0, 3700.0, 3999.0])
def test_hermite_derivada_analitica_vs_diferencias_finitas(re):
    q = _q_de_re(re)
    args = (60.0, D_H, 1.5e-6, 0.5)
    p = F.perdida_tuberia(q, *args, **KW_H)
    dq = q * 1e-6
    hp = F.perdida_tuberia(q + dq, *args, **KW_H).h_m
    hm = F.perdida_tuberia(q - dq, *args, **KW_H).h_m
    num = (float(hp[0]) - float(hm[0])) / (2 * dq)
    assert p.regimen[0] == F.TRANSICION
    assert abs(float(p.dh[0]) - num) / num <= 1e-5


def test_hermite_con_limites_iguales_o_invertidos_es_caso_invalido():
    for lam, turb in ((3000.0, 3000.0), (4000.0, 2000.0)):
        kw = {**KW_H, "re_lam_max": lam, "re_turb_min": turb}
        with pytest.raises(CasoInvalido):
            F.perdida_tuberia(_q_de_re(2500.0), 10.0, D_H, 1.5e-6, 0.0, **kw)


def test_hermite_no_usa_coeficientes_fijos_con_otros_limites_sigue_siendo_continuo():
    lam, turb = 1500.0, 6000.0
    kw = {**KW_H, "re_lam_max": lam, "re_turb_min": turb}
    er = 2e-4
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        assert abs(_f_en(lam, er, kw) - 64.0 / lam) <= 1e-15
        assert abs(_f_en(turb, er, kw) - ff.Colebrook(turb, er)) / ff.Colebrook(turb, er) <= 1e-9
        f_in = F.f_transicion_hermite(
            np.array([turb * (1 - 1e-13)]), er, lam, turb, TOL_CB_FX, IT_CB_FX
        )[0]
        assert abs(float(f_in[0]) - ff.Colebrook(turb, er)) / ff.Colebrook(turb, er) <= 1e-9


def test_colebrook_sin_interpolar_mantiene_el_salto_en_re_laminar_max():
    """Control negativo: el método antiguo sigue siendo discontinuo (salto >= 0,01 en f)."""
    kw = {**KW, "metodo_transicion": F.COLEBROOK_SIN_INTERPOLAR}
    f_lam = _f_en(LIM_LAM_FX, 1e-5, kw)
    f_sobre = _f_en(LIM_LAM_FX * (1.0 + 1e-9), 1e-5, kw)
    assert f_sobre - f_lam >= 0.01
    # y con Hermite el mismo punto no salta
    assert abs(_f_en(LIM_LAM_FX * (1.0 + 1e-9), 1e-5) - f_lam) <= 1e-9


def test_hermite_coincide_con_el_polinomio_del_manual_de_epanet_escrito_a_mano():
    """Oráculo: fórmula del manual de EPANET (analysis_algorithms), escrita a mano aquí.

    f = X1 + R(X2 + R(X3 + X4)), R = Re/2000, FA = Y3^-2, FB = FA(2 - 0.00514215/(Y2 Y3)),
    Y3 = -0.86859 ln(e/3.7d + 5.74/4000^0.9). Y2 se evalúa en Re = 4000 (como una constante; en el
    código fuente de EPANET es una constante, y solo así el polinomio es la Hermite de los extremos
    declarados). Con Y2(Re) literal NO coincide (ver prueba siguiente). Constantes del manual.
    """

    def epanet(re, er):
        r = re / 2000.0
        y2 = er / 3.7 + 5.74 / 4000.0**0.9
        y3 = -0.86859 * math.log(er / 3.7 + 5.74 / 4000.0**0.9)
        fa = y3**-2
        fb = fa * (2.0 - 0.00514215 / (y2 * y3))
        x1 = 7.0 * fa - fb
        x2 = 0.128 - 17.0 * fa + 2.5 * fb
        x3 = -0.128 + 13.0 * fa - 2.0 * fb
        x4 = r * (0.032 - 3.0 * fa + 0.5 * fb)
        return x1 + r * (x2 + r * (x3 + x4)), fa, fb, y2, y3

    peor = 0.0
    for er in np.logspace(-6, math.log10(5e-2), 12):
        _, fa, fb, y2, y3 = epanet(3000.0, float(er))
        f2 = fa  # valor en Re = 4000
        d2 = (-fa + 0.5 * fb) / 2000.0  # df/dRe en 4000 que implica la fórmula del manual
        for re in np.linspace(2000.0, 4000.0, 41):
            f_hm, _ = F._hermite(re, 2000.0, 4000.0, 0.032, -0.032 / 2000.0, f2, d2)
            f_ep = epanet(float(re), float(er))[0]
            peor = max(peor, abs(float(f_hm) - f_ep) / f_ep)
    assert peor <= 1e-9, peor


def test_hermite_con_extremo_swamee_jain_exacto_difiere_de_epanet_solo_por_sus_constantes_redondeadas():
    """Informativo (medido): con Swamee-Jain exacto (2/ln10 en vez de 0.86859, derivada analítica) la
    diferencia con el polinomio del manual es <= 5e-6 relativa; viene de las constantes redondeadas."""
    peor = 0.0
    for er in np.logspace(-6, math.log10(5e-2), 12):
        er = float(er)
        y3 = -0.86859 * math.log(er / 3.7 + 5.74 / 4000.0**0.9)
        y2 = er / 3.7 + 5.74 / 4000.0**0.9
        fa = y3**-2
        fb = fa * (2.0 - 0.00514215 / (y2 * y3))
        u = er / 3.7 + 5.74 / 4000.0**0.9
        lg = math.log10(u)
        f2 = float(F.f_swamee_jain(4000.0, er))
        d2 = -0.5 / lg**3 * (1.0 / (u * math.log(10.0))) * (-0.9 * 5.74 * 4000.0**-1.9)
        for re in np.linspace(2100.0, 3900.0, 19):
            r = re / 2000.0
            x1 = 7.0 * fa - fb
            x2 = 0.128 - 17.0 * fa + 2.5 * fb
            x3 = -0.128 + 13.0 * fa - 2.0 * fb
            x4 = r * (0.032 - 3.0 * fa + 0.5 * fb)
            f_ep = x1 + r * (x2 + r * (x3 + x4))
            f_hm, _ = F._hermite(re, 2000.0, 4000.0, 0.032, -0.032 / 2000.0, f2, d2)
            peor = max(peor, abs(float(f_hm) - f_ep) / f_ep)
    assert peor <= 5e-6, peor
