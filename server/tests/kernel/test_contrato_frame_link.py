"""frame-link/1 (G1-T2): positivo generado con similitud FIXTURE conocida y negativos."""

import pytest
from jej_kernel import contratos

G = contratos.DIR_FIXTURES / "georref"
POS = contratos.cargar_json(G / "vinculo_fx.json")
NEG = contratos.cargar_json(G / "negativos_vinculo.json")


def test_positivo_valido_y_fixture():
    assert contratos.errores("frame-link-1", POS) == [] and POS["es_fixture"] is True
    assert sum(p["uso"] == "AJUSTE" for p in POS["puntos"]) >= 3
    assert any(p["uso"] == "COMPROBACION" for p in POS["puntos"])


@pytest.mark.parametrize("caso", NEG, ids=[n["nombre"] for n in NEG])
def test_cada_negativo_se_rechaza(caso):
    assert contratos.errores("frame-link-1", caso["instancia"]), caso["nombre"]
