"""Guardia de marcos en C1 (G1-T7): mismo marco = resultado idéntico; distinto sin vínculo = NO_EVALUADO."""

import copy

import pytest
from jej_kernel import comparar, contratos, vinculo

from . import helpers as h

H = {
    "traslacion_e_m": 500.0,
    "traslacion_n_m": -250.0,
    "delta_h_m": 1.5,
    "rotacion_deg": 2.0,
    "factor_escala": 1.0002,
}  # FIXTURE
TOL = 10.0


def _v2():
    return h.aplicar_mods(h.route_v1(), h.cargar("linea_fx_v2.mods.json")["mods"])


def _vinc(origen, destino, par, estado="CONFIRMADO"):
    return {
        "id": "FX-VINC-X",
        "marco_origen_id": origen,
        "marco_destino_id": destino,
        "estado": estado,
        "parametros": par,
    }


def _en_b(route):
    """v2 expresada en el marco B (inversa de H aplicada a los nodos)."""
    r = copy.deepcopy(route)
    inv = vinculo.invertir(H)
    for n in r["nodos"]:
        n["e_m"], n["n_m"], n["el_m"] = vinculo.aplicar(inv, (n["e_m"], n["n_m"], n["el_m"]))
    return r


def test_mismo_georeference_id_da_resultado_identico_al_actual():
    base = comparar.comparar_c1(h.route_v1(), _v2(), TOL, "FIXTURE", "v1", "v2")
    con = comparar.comparar_c1_con_marcos(
        h.route_v1(), _v2(), "FX-GEO-1", "FX-GEO-1", TOL, "FIXTURE", "v1", "v2"
    )
    assert con == base


def test_marcos_distintos_sin_vinculo_es_no_evaluado():
    r = comparar.comparar_c1_con_marcos(
        h.route_v1(), _v2(), "FX-GEO-1", "FX-GEO-2", TOL, "FIXTURE", "v1", "v2"
    )
    assert r["estado"] == "NO_EVALUADO" and r["motivo"] == "marcos distintos"
    assert "resultados" not in r
    assert r["entradas"]["a"]["georeference_id"] == "FX-GEO-1"
    # un vínculo solo PROPUESTO o entre otros marcos no habilita
    for v in (_vinc("FX-GEO-2", "FX-GEO-1", H, "PROPUESTO"), _vinc("FX-GEO-2", "FX-GEO-3", H)):
        r = comparar.comparar_c1_con_marcos(
            h.route_v1(), _v2(), "FX-GEO-1", "FX-GEO-2", TOL, "FIXTURE", vinculos=[v]
        )
        assert r["estado"] == "NO_EVALUADO"


@pytest.mark.parametrize("sentido", ["b_a_a", "a_a_b"])
def test_con_vinculo_confirmado_el_resultado_coincide_con_el_directo(sentido):
    directo = comparar.comparar_c1(h.route_v1(), _v2(), TOL, "FIXTURE", "v1", "v2")
    v = (
        _vinc("FX-GEO-2", "FX-GEO-1", H)
        if sentido == "b_a_a"
        else _vinc("FX-GEO-1", "FX-GEO-2", vinculo.invertir(H))
    )
    r = comparar.comparar_c1_con_marcos(
        h.route_v1(), _en_b(_v2()), "FX-GEO-1", "FX-GEO-2", TOL, "FIXTURE", "v1", "v2", vinculos=[v]
    )
    assert contratos.errores("comparison-1", r) == []
    assert r["resumen"] == directo["resumen"]
    for x, y in zip(r["resultados"], directo["resultados"], strict=True):
        assert (x["elemento_id"], x["categoria"]) == (y["elemento_id"], y["categoria"])
        if y["desplazamiento_mm"] is not None:
            assert x["desplazamiento_mm"] == pytest.approx(y["desplazamiento_mm"], abs=1e-3)
    assert r["entradas"]["b"]["georeference_id"] == "FX-GEO-2"
    assert any("no es una transformación geodésica rigurosa" in t for t in r["que_no_demuestra"])


def test_sin_vinculo_los_marcos_desfasados_darian_un_resultado_distinto():
    """Control negativo: tratar B (en su marco) como si fuera A da otro resultado; por eso la guardia importa."""
    directo = comparar.comparar_c1(h.route_v1(), _v2(), TOL, "FIXTURE")
    ingenuo = comparar.comparar_c1(h.route_v1(), _en_b(_v2()), TOL, "FIXTURE")
    assert ingenuo["resumen"] != directo["resumen"]


def test_invertir_es_la_inversa():
    for p in ((10.0, 20.0, 3.0), (-5e3, 7e3, 100.0)):
        ida = vinculo.aplicar(H, p)
        vuelta = vinculo.aplicar(vinculo.invertir(H), ida)
        assert max(abs(a - b) for a, b in zip(vuelta, p, strict=True)) < 1e-9
