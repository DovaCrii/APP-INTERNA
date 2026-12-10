"""issue/1: fixture positivo y negativos (T-d1). Todo FIXTURE."""

import copy

import pytest
from jej_kernel import contratos

SEG = contratos.DIR_FIXTURES / "seguimiento"
POS = contratos.cargar_json(SEG / "issue_fx.json")
NEG = contratos.cargar_json(SEG / "negativos_issue.json")


def test_fixture_positivo_valido_y_marcado():
    assert contratos.errores("issue-1", POS) == []
    assert POS["es_fixture"] is True


def test_hay_al_menos_seis_negativos():
    assert len(NEG) >= 6
    assert len({n["nombre"] for n in NEG}) == len(NEG)


@pytest.mark.parametrize("caso", NEG, ids=[n["nombre"] for n in NEG])
def test_cada_negativo_se_rechaza(caso):
    assert contratos.errores("issue-1", caso["instancia"]), caso["nombre"]


@pytest.mark.parametrize("estado", ["ABIERTA", "EN_CURSO", "DESCARTADA", "CERRADA", "RESUELTA"])
def test_if_then_de_resolucion_y_motivo(estado):
    d = copy.deepcopy(POS)
    d["estado"] = estado
    d["resolucion"] = ""
    d["motivo"] = ""
    ok = estado in ("ABIERTA", "EN_CURSO")
    assert (contratos.errores("issue-1", d) == []) is ok
    if estado == "DESCARTADA":
        d["motivo"] = "duplicada"
        assert contratos.errores("issue-1", d) == []


def test_punto_y_camara_son_opcionales():
    d = copy.deepcopy(POS)
    del d["ancla"]["punto"], d["ancla"]["camara"]
    assert contratos.errores("issue-1", d) == []
