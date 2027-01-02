import sys
from pathlib import Path

import pytest
from jej_kernel import contratos

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "scripts"))
import lint_schemas  # noqa: E402

LFX = contratos.DIR_FIXTURES / "linea_fx"
DFX = contratos.DIR_FIXTURES / "dibujo"

CASOS = [
    ("route-model-1", LFX / "linea_fx_v1.route.json"),
    ("exchange-1", LFX / "linea_fx_v1.exchange.json"),
    ("georeference-1", LFX / "georef_fx.json"),
    ("project-parameters-1", LFX / "parametros_fx.json"),
    ("layer-map-1", LFX / "layer_map_fx.json"),
    ("drawing-view-1", DFX / "vista_planta_fx.json"),
    ("drawing-view-1", DFX / "vista_corte_fx.json"),
]


def test_hay_treinta_y_dos_esquemas():
    assert len(contratos.nombres()) == 32


@pytest.mark.parametrize(
    "nombre,archivo",
    [
        ("scene-config-1", "scene_config_fx_v1.json"),
        ("scene-config-1", "scene_config_fx_v2.json"),
        ("model-generator-params-1", "generador_params_fx.json"),
        ("georeference-1", "georef_fx_validada.json"),
    ],
)
def test_fixtures_del_visor_validan(nombre, archivo):
    contratos.validar(nombre, contratos.cargar_json(contratos.DIR_FIXTURES / "visor_fx" / archivo))


def test_sketch_1_acepta_el_ejemplo_del_readme_con_jej():
    ejemplo = {
        "boceto": "visor 3D",
        "linea": "l2",
        "modelo": "l2b",
        "fecha": "2026-12-09T13:46:38.841Z",
        "coordenadas": "UTM [E, N, EL] en m",
        "camara": {"pos": [1.0, 2.0, 3.0], "mira": [1.0, 2.0, 0.0]},
        "elementos": [
            {
                "id": 4,
                "tipo": "Ruta",
                "puntos": [[1.0, 2.0, 3.0], [2.0, 2.0, 3.0]],
                "piezas": ["TUBO_hdpe_Cell_118", ""],
                "snap": ["cara", "plano de trabajo"],
                "diametro_mm": 110,
                "tramos": [{"L_m": 1.0, "horiz_m": 1.0, "dZ_m": 0.0, "pend_pct": 0.0}],
            },
            {"id": 13, "tipo": "Soporte", "puntos": [[1.0, 2.0, 3.0]], "piezas": ["QFA_ACERO"]},
        ],
        "_jej": {
            "georeference_id": None,
            "estado_georreferencia": "PENDIENTE",
            "modelo_version": 1,
            "piezas_jej_id": [],
        },
    }
    contratos.validar("sketch-1", ejemplo)
    ejemplo["_jej"].pop("modelo_version")
    assert contratos.errores("sketch-1", ejemplo)


@pytest.mark.parametrize("nombre,ruta", CASOS, ids=lambda x: getattr(x, "name", x))
def test_fixture_valida(nombre, ruta):
    contratos.validar(nombre, contratos.cargar_json(ruta))


def test_todos_los_esquemas_son_validos_y_pasan_lint_unidades():
    for nombre in contratos.nombres():
        assert lint_schemas.revisar(contratos.esquema(nombre)) == [], nombre


def test_lint_control_negativo_numero_sin_unidad():
    malo = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "properties": {"largo": {"type": "number"}},
    }
    hallazgos = lint_schemas.revisar(malo)
    assert any("largo" in h for h in hallazgos)


def test_lint_control_negativo_valor_sin_unidad():
    malo = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "properties": {"valor": {"type": "number"}},
    }
    assert any("unidad" in h for h in lint_schemas.revisar(malo))


def test_reloj_con_fecha_exige_procedencia_y_fuente():
    r = contratos.cargar_json(LFX / "linea_fx_v1.route.json")
    r["relojes"]["diseno"]["procedencia"] = "NO_APLICA"
    assert contratos.errores("route-model-1", r)
    r = contratos.cargar_json(LFX / "linea_fx_v1.route.json")
    r["relojes"]["diseno"]["fuente"] = ""
    assert contratos.errores("route-model-1", r)


def test_route_model_rechaza_campos_extra_y_unidades_malas():
    r = contratos.cargar_json(LFX / "linea_fx_v1.route.json")
    r["nodos"][0]["extra"] = 1
    assert contratos.errores("route-model-1", r)
    r = contratos.cargar_json(LFX / "linea_fx_v1.route.json")
    r["tramos"][0]["od_mm"] = -1
    assert contratos.errores("route-model-1", r)


def test_exchange_acepta_ref_herramienta():
    e = contratos.cargar_json(LFX / "linea_fx_v1.exchange.json")
    e["soportes"][0]["ref_herramienta"] = {"tipo": "HANDLE_DWG", "valor": "2A"}
    contratos.validar("exchange-1", e)


def test_parametros_no_fixture_exigen_procedencia_informada():
    p = contratos.cargar_json(LFX / "parametros_fx.json")
    p["es_fixture"] = False
    assert contratos.errores("project-parameters-1", p)


def test_drawing_view_corte_exige_estacion():
    v = contratos.cargar_json(DFX / "vista_corte_fx.json")
    del v["estacion_m"]
    assert contratos.errores("drawing-view-1", v)
    v = contratos.cargar_json(DFX / "vista_planta_fx.json")
    v["estacion_m"] = 1.0
    assert contratos.errores("drawing-view-1", v)


def test_cronograma_csv_encabezado_coincide_con_esquema():
    esq = contratos.esquema("schedule-csv-1")
    linea = (
        (contratos.DIR_FIXTURES / "cronograma" / "fx_cronograma.csv")
        .read_text(encoding="utf-8")
        .splitlines()[0]
    )
    assert linea.split(";") == esq["x-jej-csv"]["encabezado"]
