"""vinculo (G1-T5): similitud 2D + Δh por mínimos cuadrados y composición con el Marco. Todo FIXTURE sintético."""

import copy
import math
import random

import pytest
from jej_kernel import contratos, geo, vinculo

VERDAD = {
    "traslacion_e_m": 1000.0,
    "traslacion_n_m": -2000.0,
    "delta_h_m": 0.25,
    "rotacion_deg": 0.5,
    "factor_escala": 1.00005,
}  # FIXTURE: parámetros conocidos
ORIGENES = [
    (100.0, 100.0, 10.0),
    (200.0, 150.0, 12.0),
    (150.0, 300.0, 11.0),
    (80.0, 250.0, 10.5),
    (260.0, 40.0, 9.0),
]


def _puntos(par=VERDAD, origenes=ORIGENES, uso="AJUSTE"):
    return [
        {"id": f"P{i}", "uso": uso, "origen_m": list(o), "destino_m": list(vinculo.aplicar(par, o)), "fuente": "FIXTURE"}
        for i, o in enumerate(origenes, 1)
    ]  # fmt: skip


def test_recupera_parametros_con_error_relativo_menor_1e9():
    aj = vinculo.ajustar_similitud_2d(_puntos())
    for k, v in VERDAD.items():
        assert abs(aj["parametros"][k] - v) <= 1e-9 * max(1.0, abs(v)), k


def test_residuos_con_datos_exactos_bajo_0_01_mm():
    aj = vinculo.ajustar_similitud_2d(_puntos())
    assert max(r["d2d_mm"] for r in aj["residuos"]) <= 0.01
    assert max(abs(r["dh_mm"]) for r in aj["residuos"]) <= 0.01
    assert aj["rms"]["ajuste_2d_mm"] <= 0.01 and aj["maximos"]["comprobacion_2d_mm"] is None


def test_error_de_50_mm_en_un_punto_lo_marca_con_control_negativo():
    pts = _puntos()
    limpio = vinculo.ajustar_similitud_2d(pts)
    assert (
        max(r["d2d_mm"] for r in limpio["residuos"]) <= 0.01
    )  # control negativo: sin error nada se marca
    pts[2]["destino_m"][0] += 0.050
    aj = vinculo.ajustar_similitud_2d(pts)
    peor = max(aj["residuos"], key=lambda r: r["d2d_mm"])
    assert peor["id"] == "P3" and peor["d2d_mm"] > 20.0
    assert all(r["d2d_mm"] < peor["d2d_mm"] for r in aj["residuos"] if r["id"] != "P3")


def test_puntos_de_comprobacion_no_entran_al_ajuste():
    pts = _puntos() + _puntos(origenes=[(180.0, 220.0, 11.5)], uso="COMPROBACION")
    pts[-1]["id"] = "C1"
    pts[-1]["destino_m"][0] += 0.003
    aj = vinculo.ajustar_similitud_2d(pts)
    assert abs(aj["parametros"]["factor_escala"] - VERDAD["factor_escala"]) < 1e-9
    assert aj["maximos"]["comprobacion_2d_mm"] == pytest.approx(3.0, abs=0.01)


def test_golden_composicion_equivale_a_aplicar_h_al_proyectado_de_l():
    rng = random.Random(7)
    marcos = [
        geo.Marco(300000.0, 6000000.0, 100.0, 15.0, 1.0),
        geo.Marco(300000.0, 6000000.0, 100.0, -170.0, 0.9996),
    ]
    for ml in marcos:
        mc = vinculo.componer(ml, VERDAD)
        for _ in range(1000):
            s = (rng.uniform(-1e5, 1e5), rng.uniform(-1e5, 1e5), rng.uniform(-5e4, 5e4))
            a = geo.escena_a_proyectado(s, mc)
            b = vinculo.aplicar(VERDAD, geo.escena_a_proyectado(s, ml))
            assert max(abs(x - y) for x, y in zip(a, b, strict=True)) * 1000.0 <= 0.01


def test_composicion_formulas_de_la_ficha():
    ml = geo.Marco(10.0, 20.0, 5.0, 30.0, 0.9998)
    mc = vinculo.componer(ml, VERDAD)
    assert mc.factor_escala == pytest.approx(ml.factor_escala * VERDAD["factor_escala"], rel=1e-15)
    assert mc.rotacion_deg == pytest.approx(30.5, abs=1e-12)
    assert mc.h0_m == pytest.approx(5.25, abs=1e-12)
    assert (mc.e0_m, mc.n0_m) == pytest.approx(vinculo.aplicar(VERDAD, (10.0, 20.0, 5.0))[:2])


def test_rechaza_menos_de_3_puntos_de_ajuste():
    with pytest.raises(vinculo.VinculoInvalido, match="al menos 3"):
        vinculo.ajustar_similitud_2d(_puntos(origenes=ORIGENES[:2]))
    # los de comprobación no cuentan como ajuste
    con_c = _puntos(origenes=ORIGENES[:2]) + _puntos(origenes=ORIGENES[2:], uso="COMPROBACION")
    with pytest.raises(vinculo.VinculoInvalido):
        vinculo.ajustar_similitud_2d(con_c)


def test_rechaza_colineales_y_coincidentes():
    with pytest.raises(vinculo.VinculoInvalido, match="colineales"):
        vinculo.ajustar_similitud_2d(
            _puntos(origenes=[(0.0, 0.0, 1.0), (10.0, 5.0, 1.0), (20.0, 10.0, 1.0)])
        )
    with pytest.raises(vinculo.VinculoInvalido, match="coincidentes"):
        vinculo.ajustar_similitud_2d(_puntos(origenes=[(1.0, 1.0, 1.0)] * 3))


def test_rechaza_escala_1000_con_mensaje_de_unidades():
    mm = dict(VERDAD, factor_escala=1000.0)
    with pytest.raises(vinculo.VinculoInvalido, match="revise unidades"):
        vinculo.ajustar_similitud_2d(_puntos(par=mm))


def test_fixture_del_contrato_es_consistente_y_alterarlo_se_detecta():
    v = contratos.cargar_json(contratos.DIR_FIXTURES / "georref" / "vinculo_fx.json")
    assert vinculo.verificar_vinculo(v) == []
    assert vinculo.dentro_de_tolerancia(v) is True
    x = copy.deepcopy(v)
    x["residuos"][0]["d2d_mm"] += 1.0
    assert vinculo.verificar_vinculo(x)
    y = copy.deepcopy(v)
    y["puntos"][0]["destino_m"][0] += 0.1
    assert vinculo.verificar_vinculo(y)
    z = copy.deepcopy(v)
    z["tolerancias"]["residuo_2d_mm"]["valor"] = 0.0001
    assert vinculo.dentro_de_tolerancia(z) is False


def test_envolver_angulo():
    assert vinculo._envolver_deg(190.0) == pytest.approx(-170.0)
    assert vinculo._envolver_deg(-190.0) == pytest.approx(170.0)
    assert math.isclose(vinculo._envolver_deg(180.0), 180.0)
