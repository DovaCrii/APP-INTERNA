"""Encargo 21 T6 (ADR 0045 V4): compatibilidad vuelo-marco solo por igualdad declarada de EPSG."""

import copy

import pytest
from jej_kernel import contratos
from jej_topo import vuelo_marco as vm

VALIDO = contratos.cargar_json(contratos.DIR_FIXTURES / "aerogeo_flight" / "valido.json")
SIN = contratos.cargar_json(contratos.DIR_FIXTURES / "aerogeo_flight" / "sin_proyectada.json")
MARCO = contratos.cargar_json(contratos.DIR_FIXTURES / "georref" / "marco_epsg_declarado_fx.json")


def _marco(h, v):
    m = copy.deepcopy(MARCO)
    m["crs_horizontal"]["epsg"], m["crs_vertical"]["epsg"] = h, v
    return m


def test_igualdad_horizontal_y_vertical_es_compatible():
    assert vm.compatibilidad(VALIDO, _marco(990002, 990003)) == vm.COMPATIBLE


@pytest.mark.parametrize(
    "h,v", [(990009, 990003), (990002, 990009), (990009, 990009), (990009, None), (None, 990009)]
)
def test_control_9_marco_con_epsg_distinto_es_incompatible(h, v):
    assert vm.compatibilidad(VALIDO, _marco(h, v)) == vm.INCOMPATIBLE


@pytest.mark.parametrize("h,v", [(None, None), (990002, None), (None, 990003)])
def test_marco_sin_epsg_declarado_no_es_verificable(h, v):
    assert vm.compatibilidad(VALIDO, _marco(h, v)) == vm.NO_VERIFICABLE


def test_vuelo_sin_vertical_declarado_no_es_verificable_aunque_el_horizontal_coincida():
    d = copy.deepcopy(VALIDO)
    d["referencia"]["entrega_proyectada"]["crs_vertical"]["epsg"] = None
    assert vm.compatibilidad(d, _marco(990002, 990003)) == vm.NO_VERIFICABLE
    assert vm.compatibilidad(d, _marco(990009, 990003)) == vm.INCOMPATIBLE


def test_vuelo_sin_entrega_proyectada_no_es_verificable():
    assert vm.compatibilidad(SIN, _marco(990002, 990003)) == vm.NO_VERIFICABLE


@pytest.mark.parametrize("candidato", [VALIDO, SIN])
@pytest.mark.parametrize("h,v", [(990002, 990003), (990009, 990003), (None, None)])
def test_control_9b_el_estado_de_georreferencia_sigue_pendiente_y_nada_se_muta(candidato, h, v):
    c, m = copy.deepcopy(candidato), _marco(h, v)
    antes_c, antes_m = copy.deepcopy(c), copy.deepcopy(m)
    r = vm.evaluar(c, m)
    assert r.resultado in (vm.COMPATIBLE, vm.INCOMPATIBLE, vm.NO_VERIFICABLE) and r.motivos
    assert c == antes_c and m == antes_m
    assert c["estado_georreferencia"] == "PENDIENTE_DECLARAR" and c["estado"] == "CANDIDATO"
