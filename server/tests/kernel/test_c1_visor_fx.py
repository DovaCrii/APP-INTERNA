"""Encargo 9 T6: la comparación C1 que consume el visor sale del kernel, con tolerancia FIXTURE con fuente."""

import json
from pathlib import Path

import pytest
from jej_kernel import comparar, contratos

from . import helpers as h

RAIZ = Path(__file__).resolve().parents[3]
TOL = contratos.cargar_json(RAIZ / "scripts" / "datos_fx" / "c1_tolerancia_fx.json")[
    "c1_tol_pos_mm"
]
ESP = h.cargar("c1_esperado_v1_v2.json")


def _v2():
    return h.aplicar_mods(h.route_v1(), h.cargar("linea_fx_v2.mods.json")["mods"])


def _c1():
    return comparar.comparar_c1(h.route_v1(), _v2(), TOL["valor"], TOL["fuente"], "v1", "v2")


def test_tolerancia_es_fixture_con_unidad_y_fuente():
    assert TOL["unidad"] == "mm"
    assert TOL["fuente"] == "FIXTURE"
    assert isinstance(TOL["valor"], (int, float)) and TOL["valor"] > 0


def test_c1_del_visor_valida_contra_el_contrato_y_trae_que_no_demuestra():
    c = _c1()
    contratos.validar("comparison-1", c)
    assert c["que_no_demuestra"]
    assert c["tolerancias"]["c1_tol_pos_mm"] == {
        "valor": TOL["valor"],
        "unidad": "mm",
        "fuente": "FIXTURE",
    }
    assert c["resumen"] == ESP["resumen"]


def test_c1_es_determinista_tres_corridas_mismo_json():
    textos = {json.dumps(_c1(), indent=2, ensure_ascii=False, sort_keys=False) for _ in range(3)}
    assert len(textos) == 1


def test_control_negativo_sin_fuente_el_contrato_rechaza():
    c = _c1()
    del c["tolerancias"]["c1_tol_pos_mm"]["fuente"]
    with pytest.raises(contratos.ContratoInvalido):
        contratos.validar("comparison-1", c)


def test_control_negativo_sin_que_no_demuestra_el_contrato_rechaza():
    c = _c1()
    del c["que_no_demuestra"]
    with pytest.raises(contratos.ContratoInvalido):
        contratos.validar("comparison-1", c)
