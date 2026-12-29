"""viewer-package/1 y viewer-ifc-elements/1 (E42, ADR 0048).

Cada negativo de `negativos.json` es un positivo más un solo cambio (`valor` ausente = quitar la clave).
"""

import copy

import pytest
from jej_kernel import contratos

V = contratos.DIR_FIXTURES / "visor_paquete"
POSITIVOS = {
    "nube_laz_fx.json": "viewer-package-1",
    "nube_e57_fx.json": "viewer-package-1",
    "ifc_fx.json": "viewer-package-1",
    "elementos_fx.json": "viewer-ifc-elements-1",
    "propiedades_fx.json": "viewer-ifc-elements-1",
}
NEG = contratos.cargar_json(V / "negativos.json")
OBLIGATORIOS = {
    "sin_unidad",
    "sha_origen_ausente",
    "sin_herramientas",
    "sin_que_no_demuestra",
    "paso_guardado_0001",
    "laz_sin_original",
    "e57_con_original",
    "sin_unidad_lineal",
    "nombre_con_ruta",
    "cuarto_archivo_en_nube",
    "estado_georreferencia_presente",
    "omitido_codigo_desconocido",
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


@pytest.mark.parametrize("nombre,esquema", POSITIVOS.items())
def test_positivos_validos(nombre, esquema):
    assert contratos.errores(esquema, contratos.cargar_json(V / nombre)) == []


def test_los_negativos_cubren_los_obligatorios():
    nombres = [n["nombre"] for n in NEG]
    assert OBLIGATORIOS <= set(nombres) and len(nombres) == len(set(nombres))


@pytest.mark.parametrize("caso", NEG, ids=[n["nombre"] for n in NEG])
def test_cada_negativo_falla_solo_por_su_defecto(caso):
    errores = contratos.errores(POSITIVOS[caso["base"]], _mutar(caso))
    assert len(errores) == 1, errores


def test_una_fuente_citada_vale_en_un_paquete_real():
    """Control del control: `real_con_parametro_fixture` falla por el rótulo, no por `es_fixture`."""
    doc = contratos.cargar_json(V / "ifc_fx.json")
    doc["es_fixture"] = False
    doc["parametros"][0]["fuente"] = "Norma citada"
    assert contratos.errores("viewer-package-1", doc) == []
