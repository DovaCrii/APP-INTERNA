"""topo-derivative/1 (Topo-T4, ADR 0034): positivos FIXTURE y negativos (sin fuente, sin SHA, sin marco, estado ≠ DERIVADO)."""

import pytest
from jej_kernel import contratos

T = contratos.DIR_FIXTURES / "topo"
POSITIVOS = ["derivado_mdt_fx.json", "derivado_curvas_fx.json", "derivado_real_con_fuente_fx.json"]
NEG = contratos.cargar_json(T / "negativos_derivado.json")
OBLIGATORIOS = {
    "parametro_sin_fuente",
    "sha_origen_ausente",
    "marco_id_ausente",
    "estado_confirmado",
}


@pytest.mark.parametrize("nombre", POSITIVOS)
def test_positivos_validos(nombre):
    doc = contratos.cargar_json(T / nombre)
    assert contratos.errores("topo-derivative-1", doc) == []
    assert doc["estado"] == "DERIVADO"


def test_positivo_fixture_solo_con_parametros_fixture():
    doc = contratos.cargar_json(T / "derivado_mdt_fx.json")
    assert doc["es_fixture"] is True and all(p["fuente"] == "FIXTURE" for p in doc["parametros"])


def test_hay_al_menos_4_negativos_y_cubren_los_obligatorios():
    assert len(NEG) >= 4 and OBLIGATORIOS <= {n["nombre"] for n in NEG}


@pytest.mark.parametrize("caso", NEG, ids=[n["nombre"] for n in NEG])
def test_cada_negativo_se_rechaza(caso):
    assert contratos.errores("topo-derivative-1", caso["instancia"]), caso["nombre"]


def test_los_negativos_fallan_solo_por_su_defecto():
    """Control del control: restituido el campo, la instancia base valida (el rechazo no es accidental)."""
    base = contratos.cargar_json(T / "derivado_mdt_fx.json")
    assert contratos.errores("topo-derivative-1", base) == []
    extra = dict(base, campo_extra=1)
    assert contratos.errores("topo-derivative-1", extra)
