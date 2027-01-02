"""Los tipos del visor salen del contrato (encargo 60). Los controles cambian una COPIA en memoria."""

from __future__ import annotations

import importlib.util
import json
from copy import deepcopy
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
_ESPEC = importlib.util.spec_from_file_location(
    "gen_tipos_visor", RAIZ / "scripts" / "gen_tipos_visor.py"
)
gen = importlib.util.module_from_spec(_ESPEC)
_ESPEC.loader.exec_module(gen)

ESQUEMA = json.loads(gen.ENTRADA.read_text(encoding="utf-8"))
ESCRITO = gen.SALIDA.read_text(encoding="utf-8")


def test_regenerar_da_el_mismo_texto():
    assert gen.generar(ESQUEMA) == ESCRITO, "ejecute: pixi run gen-tipos-visor"


def test_los_tipos_de_la_nota_salen_de_su_contrato():
    esquema = json.loads(gen.ENTRADA_NOTA.read_text(encoding="utf-8"))
    texto = gen.generar(esquema, nombre=gen.NOMBRE_NOTA, origen="viewer-note-1")
    assert texto == gen.SALIDA_NOTA.read_text(encoding="utf-8"), "ejecute: pixi run gen-tipos-visor"
    copia = deepcopy(esquema)
    copia["properties"]["texto"] = {"type": "number"}
    assert gen.generar(copia, nombre=gen.NOMBRE_NOTA, origen="viewer-note-1") != texto


def test_las_condiciones_de_la_raiz_quedan_listadas():
    assert ESCRITO.count("//   allOf[") == len(ESQUEMA["allOf"])


def _renombrar(e):
    e["properties"]["identificador"] = e["properties"].pop("id")
    e["required"][e["required"].index("id")] = "identificador"


def _opcional(e):
    e["required"].remove("unidad")


def _enum(e):
    e["properties"]["tipo"]["enum"].append("MALLA")


@pytest.mark.parametrize("cambio", [_renombrar, _opcional, _enum])
def test_control_negativo_un_cambio_del_esquema_cambia_los_tipos(cambio):
    copia = deepcopy(ESQUEMA)
    cambio(copia)
    assert gen.generar(copia) != ESCRITO


@pytest.mark.parametrize(
    "nodo",
    [
        {"oneOf": [{"type": "string"}]},
        {"type": "object", "additionalProperties": True, "properties": {}},
        {"type": "array"},
        {"$ref": "#/$defs/x"},
        {},
    ],
    ids=["oneOf", "objeto-abierto", "arreglo-sin-items", "ref-local", "vacio"],
)
def test_una_construccion_no_soportada_es_un_error(nodo):
    copia = deepcopy(ESQUEMA)
    copia["properties"]["nueva"] = nodo
    with pytest.raises(gen.NoSoportado):
        gen.generar(copia)
