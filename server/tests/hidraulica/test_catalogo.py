"""T4: catálogos con fuente obligatoria y propagación de es_fixture."""

import json

import pytest
from jej_hidraulica import catalogo
from jej_hidraulica.base import valores
from jej_hidraulica.errores import (
    CasoInvalido,
    DatoSinFuente,
    ProcedenciaIncoherente,
    UnidadIncorrecta,
)

from .helpers_hid import HFX, aplicar, cargar

REFS = cargar("caso_linea_fx.json")["catalogos"]


def _copiar(tmp_path, nombre, mods):
    doc = aplicar(cargar(nombre), mods)
    ruta = tmp_path / nombre
    ruta.write_text(json.dumps(doc), encoding="utf-8")
    return ruta


def test_carga_de_fixtures_y_es_fixture():
    c = catalogo.cargar_catalogos(HFX, REFS)
    assert c.es_fixture is True
    assert c.fluido.densidad.valor == 998.0 and c.fluido.densidad.es_fixture
    assert ("FX-SPEC@1", 100.0) in c.tuberias
    assert c.componentes["FX-CODO-A"].k.valor == 0.9
    assert c.componentes["FX-CODO-SIN-K"].k is None
    assert set(c.sha256) == {"fluido", "material", "componentes"}
    assert all(len(v) == 64 for v in c.sha256.values())


def test_sha_del_catalogo_es_estable():
    assert (
        catalogo.cargar_catalogos(HFX, REFS).sha256 == catalogo.cargar_catalogos(HFX, REFS).sha256
    )


@pytest.mark.parametrize("fuente", ["", "   "])
def test_fuente_vacia_da_dato_sin_fuente(tmp_path, fuente):
    ruta = _copiar(
        tmp_path, "fluido_agua_fx.json", [{"set": "propiedades/densidad/fuente", "valor": fuente}]
    )
    with pytest.raises(DatoSinFuente) as e:
        catalogo.cargar_documento(ruta, "fluid-1")
    assert "densidad" in e.value.ruta


def test_fuente_ausente_da_dato_sin_fuente(tmp_path):
    ruta = _copiar(tmp_path, "material_fx.json", [{"remove": "tuberias/0/diametro_interno/fuente"}])
    with pytest.raises(DatoSinFuente):
        catalogo.cargar_documento(ruta, "material-1")


def test_fixture_con_procedencia_distinta_es_incoherente(tmp_path):
    ruta = _copiar(
        tmp_path,
        "fluido_agua_fx.json",
        [{"set": "propiedades/densidad/procedencia", "valor": "INFORMADO_PERSONA"}],
    )
    with pytest.raises(ProcedenciaIncoherente):
        catalogo.cargar_documento(ruta, "fluid-1")


def test_no_fixture_con_procedencia_fixture_es_incoherente(tmp_path):
    ruta = _copiar(tmp_path, "fluido_agua_fx.json", [{"set": "es_fixture", "valor": False}])
    with pytest.raises(ProcedenciaIncoherente):
        catalogo.cargar_documento(ruta, "fluid-1")


def test_es_fixture_false_se_propaga_cuando_todo_es_informado(tmp_path):
    doc = cargar("fluido_agua_fx.json")
    doc["es_fixture"] = False
    for _, d in valores.datos_de(doc):
        d["procedencia"] = "INFORMADO_PERSONA"
        d["fuente"] = "persona de prueba"
    (tmp_path / "f.json").write_text(json.dumps(doc), encoding="utf-8")
    for n in ("material_fx.json", "componentes_fx.json"):
        (tmp_path / n).write_text(json.dumps(cargar(n)), encoding="utf-8")
    refs = {
        "fluido": "f.json",
        "material": "material_fx.json",
        "componentes": "componentes_fx.json",
    }
    c = catalogo.cargar_catalogos(tmp_path, refs)
    assert c.fluido.es_fixture is False
    assert c.es_fixture is True  # los otros catálogos siguen siendo FIXTURE


def test_unidad_incorrecta_en_a_dato():
    with pytest.raises(UnidadIncorrecta):
        valores.a_dato(
            {"valor": 1, "unidad": "g/cm3", "procedencia": "FIXTURE", "fuente": "x"}, "kg/m3", "r"
        )
    assert valores.a_dato(None, "kg/m3", "r") is None


def test_diametro_interno_desde_catalogo_y_metodo_sdr():
    c = catalogo.cargar_catalogos(HFX, REFS)
    di, origen = c.tuberias[("FX-SPEC@1", 100.0)].diametro_interno_m(10.0)
    assert di == pytest.approx(0.080, abs=1e-15) and origen == "CATALOGO"
    di, origen = c.tuberias[("FX-SPEC-SDR@1", 100.0)].diametro_interno_m(10.0)
    assert di == pytest.approx(0.080, abs=1e-15) and origen.startswith("SDR:FIXTURE")
    assert c.tuberias[("FX-SPEC-SDR@1", 100.0)].diametro_interno_m(None) == (None, None)


def test_sdr_nunca_para_acero():
    t = catalogo.Tuberia("A@1", "ACERO", "ACERO", 100.0, None, "NORMA", None)
    with pytest.raises(CasoInvalido):
        t.diametro_interno_m(10.0)


def test_tuberia_sin_di_ni_sdr_no_da_diametro():
    t = catalogo.Tuberia("A@1", "M", "OTRO", 100.0, None, None, None)
    assert t.diametro_interno_m(10.0) == (None, None)
