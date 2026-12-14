import copy

import pytest
from jej_kernel import contratos

NEG = contratos.cargar_json(contratos.DIR_FIXTURES / "perfil" / "negativos_perfil.json")


def _aplicar(caso: dict) -> dict:
    doc = copy.deepcopy(NEG["base"])
    for clave in caso["quitar"]:
        doc.pop(clave)
    doc.update(caso["fijar"])
    return doc


def test_la_base_valida():
    assert contratos.errores("profile-view-1", NEG["base"]) == []


def test_hay_al_menos_seis_casos_negativos():
    assert len(NEG["casos"]) >= 6


@pytest.mark.parametrize("nombre", sorted(NEG["casos"]))
def test_caso_negativo_se_rechaza(nombre):
    assert contratos.errores("profile-view-1", _aplicar(NEG["casos"][nombre])), nombre


def test_enums_de_tipo_vienen_de_route_model():
    esq = contratos.esquema("profile-view-1")["$defs"]
    assert "$ref" in esq["nodo"]["properties"]["tipo"]
    doc = copy.deepcopy(NEG["base"])
    doc["nodos"][0]["tipo"] = "INVENTADO"
    assert contratos.errores("profile-view-1", doc)
