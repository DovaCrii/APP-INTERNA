"""viewer-note/1 (encargo 67, ADR 0057).

Cada negativo de `negativos.json` es un positivo más un solo cambio (`valor` ausente = quitar la clave).
"""

import copy

import pytest
from jej_kernel import contratos

V = contratos.DIR_FIXTURES / "viewer_note"
POSITIVOS = ("punto_fx.json", "elemento_fx.json", "medida_fx.json")
NEG = contratos.cargar_json(V / "negativos.json")
OBLIGATORIOS = {
    "sin_ancla",
    "ancla_de_otro_tipo",
    "global_id_nulo",
    "elemento_en_una_nube",
    "tres_puntos_en_una_medida",
    "medida_sin_avisos",
    "origen_no_entero",
    "unidad_distinta_de_metro",
    "texto_vacio",
    "estado_presente",
    "que_no_demuestra_vacio",
}


def _mutar(caso: dict) -> dict:
    doc = copy.deepcopy(contratos.cargar_json(V / caso["base"]))
    *camino, ultimo = caso["ruta"].strip("/").split("/")
    nodo = doc
    for parte in camino:
        nodo = nodo[int(parte)] if isinstance(nodo, list) else nodo[parte]
    if isinstance(nodo, list):
        if ultimo == "-":
            nodo.append(caso["valor"])
        else:
            nodo[int(ultimo)] = caso["valor"]
    elif "valor" in caso:
        nodo[ultimo] = caso["valor"]
    else:
        del nodo[ultimo]
    return doc


@pytest.mark.parametrize("nombre", POSITIVOS)
def test_positivos_validos(nombre):
    assert contratos.errores("viewer-note-1", contratos.cargar_json(V / nombre)) == []


def test_los_negativos_cubren_los_obligatorios():
    nombres = [n["nombre"] for n in NEG]
    assert OBLIGATORIOS <= set(nombres) and len(nombres) == len(set(nombres))


@pytest.mark.parametrize("caso", NEG, ids=[n["nombre"] for n in NEG])
def test_cada_negativo_falla_solo_por_su_defecto(caso):
    errores = contratos.errores("viewer-note-1", _mutar(caso))
    assert len(errores) == 1, errores
