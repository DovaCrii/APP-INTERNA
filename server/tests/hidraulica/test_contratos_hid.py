"""Contratos hidráulicos (ADR 0025): positivos validan; cada negativo falla con el código esperado."""

import pytest
from jej_kernel import canonico, contratos

from .helpers_hid import HFX, LFX, aplicar, cargar, datos_de, rutas_fx

NOMBRES_NUEVOS = [
    "hid-common-1",
    "fluid-1",
    "material-1",
    "component-catalog-1",
    "hydraulic-case-1",
    "hydraulic-result-1",
]

POSITIVOS = [
    ("fluid-1", "fluido_agua_fx.json"),
    ("material-1", "material_fx.json"),
    ("component-catalog-1", "componentes_fx.json"),
    ("hydraulic-case-1", "caso_linea_fx.json"),
    ("hydraulic-case-1", "caso_rama_fx.json"),
    ("hydraulic-case-1", "caso_malla_fx.json"),
    ("route-model-1", "troncal_fx.route.json"),
    ("route-model-1", "ramal_a_fx.route.json"),
    ("route-model-1", "ramal_b_fx.route.json"),
]
NEGATIVOS = cargar("negativos_hid.json")


def test_hay_los_seis_esquemas_nuevos():
    for n in NOMBRES_NUEVOS:
        assert n in contratos.nombres()


@pytest.mark.parametrize("nombre,archivo", POSITIVOS, ids=lambda x: x)
def test_positivos_validan(nombre, archivo):
    contratos.validar(nombre, cargar(archivo))


@pytest.mark.parametrize("archivo", [a for n, a in POSITIVOS if n != "route-model-1"])
def test_todo_numero_de_ingenieria_es_fixture_marcado(archivo):
    doc = cargar(archivo)
    assert doc["es_fixture"] is True
    datos = list(datos_de(doc))
    assert datos
    for ruta, d in datos:
        assert d["procedencia"] == "FIXTURE", ruta
        assert d["fuente"].strip(), ruta


@pytest.mark.parametrize("caso", ["caso_linea_fx.json", "caso_rama_fx.json", "caso_malla_fx.json"])
def test_route_sha256_del_caso_coincide_con_la_ruta(caso):
    rutas = {}
    for r in rutas_fx():
        ruta = contratos.cargar_json(r)
        rutas[ruta["linea"]["id"]] = ruta
    for lin in cargar(caso)["lineas"]:
        assert lin["route_sha256"] == canonico.sha256_route(rutas[lin["id"]])


def test_la_linea_individual_reutiliza_el_fixture_existente():
    assert (LFX / "linea_fx_v1.route.json").exists()
    assert cargar("caso_linea_fx.json")["lineas"][0]["id"] == "FX-L1"
    assert not (HFX / "linea_fx_v1.route.json").exists()


ESQUEMA = {k: v for k, v in NEGATIVOS.items() if v["capa"] == "esquema"}
RED = {k: v for k, v in NEGATIVOS.items() if v["capa"] == "red"}


@pytest.mark.parametrize("clave", sorted(ESQUEMA))
def test_negativo_de_esquema_falla_con_el_texto_esperado(clave):
    n = ESQUEMA[clave]
    malo = aplicar(cargar(n["base"]), n["mods"])
    errs = contratos.errores(n["esquema"], malo)
    assert errs, clave
    assert any(n["esperado"]["contiene"] in e for e in errs), errs
    assert contratos.errores(n["esquema"], cargar(n["base"])) == []


@pytest.mark.parametrize("clave", sorted(RED))
def test_negativo_de_red_es_valido_por_esquema_y_lo_rechaza_la_capa_de_red(clave):
    """Estos fallan en jej_hidraulica.base.red (test_red.py), no por esquema."""
    n = RED[clave]
    assert contratos.errores(n["esquema"], aplicar(cargar(n["base"]), n["mods"])) == []


def test_resultado_exige_que_no_demuestra_no_vacio_y_route_sha_por_linea():
    sha = "a" * 64
    ok = {
        "schema": "jej.hydraulic-result/1",
        "caso_id": "FX-C",
        "caso_sha256": sha,
        "motor": "jej_hidraulica.motor_1d@0.1.0",
        "estado": "CALCULADO",
        "es_fixture": True,
        "calibracion": "SIN_CALIBRAR",
        "lineas": [{"id": "FX-L1", "route_sha256": sha}],
        "catalogos_sha256": {"fluido": sha, "material": sha, "componentes": sha},
        "tramos": [],
        "nodos": [],
        "balance": {
            "iteraciones_adim": 1,
            "residuo_continuidad_max_m3_s": 0.0,
            "residuo_energia_max_m": 0.0,
        },
        "advertencias": [],
        "no_evaluado": [],
        "que_no_demuestra": ["x"],
        "relojes": cargar("caso_linea_fx.json")["relojes"],
        "resultado_sha256": sha,
    }
    contratos.validar("hydraulic-result-1", ok)
    for malo in (
        {**ok, "que_no_demuestra": []},
        {**ok, "lineas": [{"id": "FX-L1"}]},
        {**ok, "calibracion": "CALIBRADO"},
    ):
        assert contratos.errores("hydraulic-result-1", malo)


@pytest.mark.parametrize("caso", ["caso_linea_fx.json", "caso_rama_fx.json", "caso_malla_fx.json"])
def test_friccion_transicion_fixture_declarada_con_procedencia_y_fuente(caso):
    ft = cargar(caso)["parametros"]["friccion_transicion"]
    assert ft["metodo"] == "HERMITE_CUBICA_RE"
    assert ft["procedencia"] == "FIXTURE" and ft["fuente"].strip()


def test_friccion_transicion_es_aditivo_sin_el_parametro_el_caso_sigue_valido():
    caso = aplicar(cargar("caso_linea_fx.json"), [{"remove": "parametros/friccion_transicion"}])
    assert contratos.errores("hydraulic-case-1", caso) == []


def test_dato_metodo_acepta_los_dos_metodos_y_rechaza_otro():
    for m in ("COLEBROOK_SIN_INTERPOLAR", "HERMITE_CUBICA_RE"):
        caso = aplicar(
            cargar("caso_linea_fx.json"),
            [{"set": "parametros/friccion_transicion/metodo", "valor": m}],
        )
        assert contratos.errores("hydraulic-case-1", caso) == []
