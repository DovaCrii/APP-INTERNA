"""survey-frame/1 (G1-T1): 6 positivos, negativos y ausencia de códigos EPSG reales en los fixtures."""

import json
import re

import pytest
from jej_kernel import contratos

G = contratos.DIR_FIXTURES / "georref"
POS = sorted(G.glob("marco_*_fx.json"))
NEG = contratos.cargar_json(G / "negativos_marco.json")
EPSG_FIXTURE = {
    987654,
    987655,
    990001,
    990002,
    990003,
}  # sintéticos que NO existen en el registro EPSG (990001-3: E21)


def test_hay_seis_positivos_y_al_menos_cuatro_negativos():
    assert [p.name for p in POS] == [
        f"marco_{n}_fx.json"
        for n in (
            "epsg_declarado",
            "epsg_validado",
            "local",
            "pendiente",
            "sin_georref",
            "vinculado",
        )
    ]
    assert len(NEG) >= 4 and len({n["nombre"] for n in NEG}) == len(NEG)


@pytest.mark.parametrize("ruta", POS, ids=lambda p: p.name)
def test_cada_positivo_valido_y_marcado_fixture(ruta):
    d = contratos.cargar_json(ruta)
    assert contratos.errores("survey-frame-1", d) == [] and d["es_fixture"] is True


@pytest.mark.parametrize("caso", NEG, ids=[n["nombre"] for n in NEG])
def test_cada_negativo_se_rechaza(caso):
    assert contratos.errores("survey-frame-1", caso["instancia"]), caso["nombre"]


def _epsg_en(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "epsg" and isinstance(v, int):
                yield v
            yield from _epsg_en(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _epsg_en(v)


def test_ningun_fixture_lleva_codigos_epsg_reales():
    """grep: todo `epsg` entero en contracts/fixtures es uno de los sintéticos declarados aquí."""
    for ruta in contratos.DIR_FIXTURES.rglob("*.json"):
        assert set(_epsg_en(json.loads(ruta.read_text(encoding="utf-8")))) <= EPSG_FIXTURE, (
            ruta.name
        )
    # y ningún texto de fixture o fuente de prueba nombra un EPSG con «EPSG:nnnn»
    for ruta in contratos.DIR_FIXTURES.rglob("*.json"):
        assert not re.search(r"EPSG\s*:\s*\d{4,}", ruta.read_text(encoding="utf-8")), ruta.name
