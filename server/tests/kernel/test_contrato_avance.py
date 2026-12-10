"""T-d2: progress-cut/1, parámetros c3_* y gramática de consulta_elementos (schedule-csv/1)."""

import copy
import csv
import hashlib

import pytest
from jej_kernel import contratos

CRON = contratos.DIR_FIXTURES / "cronograma"
SHA = hashlib.sha256(b"fixture").hexdigest()


# --- project-parameters: c3_* opcionales ----------------------------------------------------
def _params():
    return contratos.cargar_json(contratos.DIR_FIXTURES / "linea_fx" / "parametros_fx.json")


def _c3():
    return contratos.cargar_json(CRON / "avance_esperado_fx.json")["entradas"]["parametros"]


def test_parametros_existentes_siguen_validos_sin_c3():
    d = _params()
    assert "c3_dia_corte" not in d["parametros"]
    assert contratos.errores("project-parameters-1", d) == []


def test_parametros_con_c3_validan():
    d = _params()
    d["parametros"].update(copy.deepcopy(_c3()))
    assert contratos.errores("project-parameters-1", d) == []


@pytest.mark.parametrize(
    "mod",
    [
        lambda p: p["c3_dia_corte"].update(valor=8),
        lambda p: p["c3_dia_corte"].update(valor=0),
        lambda p: p["c3_dia_corte"].update(valor=1.5),
        lambda p: p["c3_dia_corte"].update(unidad="mm"),
        lambda p: p["c3_dia_corte"].update(fuente=""),
        lambda p: p["c3_distribucion_plan"].update(valor="EXPONENCIAL"),
        lambda p: p["c3_distribucion_plan"].update(fuente=""),
        lambda p: p["c3_distribucion_plan"].pop("fuente"),
    ],
)
def test_parametros_c3_invalidos(mod):
    d = _params()
    d["parametros"].update(copy.deepcopy(_c3()))
    mod(d["parametros"])
    assert contratos.errores("project-parameters-1", d)


def test_parametros_reales_exigen_procedencia_informada_tambien_en_c3():
    d = _params()
    d["es_fixture"] = False
    for v in d["parametros"].values():
        v["procedencia"] = "INFORMADO_PERSONA"
    d["parametros"].update(copy.deepcopy(_c3()))  # procedencia FIXTURE
    assert contratos.errores("project-parameters-1", d)


# --- schedule-csv: gramática de consulta_elementos -------------------------------------------
def _patron():
    import re

    return re.compile(
        contratos.esquema("schedule-csv-1")["properties"]["consulta_elementos"]["pattern"]
    )


@pytest.mark.parametrize(
    "valor",
    [
        "",
        "tramo:FX-L1-S01..S04",
        "ids:FX-L1-S01",
        "ids:A|B.1|C_2".replace("_", "-"),
        "tramo:S1..S9",
    ],
)
def test_consulta_valida(valor):
    assert _patron().search(valor)


@pytest.mark.parametrize(
    "valor",
    [
        "todos",
        "ids:",
        "ids:A||B",
        "ids:A B",
        "tramo:S1..",
        "tramo:..S2",
        "tramo:A,B",
        "tramo:A1..A2|ids:B",
        "IDS:A",
        "ids:A;B",
    ],
)
def test_consulta_otra_forma_se_rechaza(valor):
    assert not _patron().search(valor)


def test_fixture_cronograma_cumple_esquema_fila_a_fila():
    esq = contratos.esquema("schedule-csv-1")["x-jej-csv"]
    with (CRON / "fx_cronograma.csv").open(encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f, delimiter=esq["delimitador"]))
    assert len(filas) == 2
    for fila in filas:
        fila["predecesoras"] = [p for p in fila["predecesoras"].split("|") if p]
        fila["peso_valor"] = float(fila["peso_valor"])
        assert contratos.errores("schedule-csv-1", fila) == []


def test_csv_negativo_tiene_filas_malas_de_varias_clases():
    texto = (CRON / "fx_cronograma_neg.csv").read_text(encoding="utf-8")
    assert texto.count("\n") >= 6
    assert "todos los tramos" in texto and "2026-13-21" in texto


# --- progress-cut/1 --------------------------------------------------------------------------
def _corte():
    return {
        "schema": "jej.progress-cut/1",
        "proyecto": "FX-PROY",
        "es_fixture": True,
        "fecha_corte": "2026-12-18",
        "entradas": {
            "cronograma_sha256": SHA,
            "linea": "FX-L1",
            "design_version_numero": 1,
            "route_sha256": SHA,
        },
        "parametros": {**copy.deepcopy(_c3())},
        "estado": "COMPLETO",
        "global": {
            "peso_total_m": 110.0,
            "tareas_evaluadas": ["FX-T1", "FX-T2"],
            "tareas_no_evaluadas": [],
            "programado_pct": 36.3636,
            "real_declarado_pct": 27.273,
            "real_verificado_pct": 9.091,
            "desviacion_pct": -9.0906,
        },
        "tareas": [
            {
                "id_externo": "FX-T1",
                "wbs": "1",
                "nombre": "Montaje tramo A",
                "inicio_plan": "2026-12-14",
                "fin_plan": "2026-12-18",
                "peso_valor": 40.0,
                "peso_unidad": "m",
                "fuente": "FIXTURE",
                "longitud_derivada_m": 40.001625,
                "estado": "EVALUADO",
                "motivos": [],
                "programado_pct": 100.0,
                "real_declarado_pct": 75.0,
                "real_verificado_pct": 25.0,
                "desviacion_pct": -25.0,
                "elementos": [
                    {
                        "id": "FX-L1-S01",
                        "longitud_m": 10.0005,
                        "completado": True,
                        "verificado": True,
                    }
                ],
            }
        ],
        "curva": [
            {
                "fecha": "2026-12-18",
                "programado_pct": 36.3636,
                "real_declarado_pct": 27.273,
                "real_verificado_pct": 9.091,
            }
        ],
        "alertas": [],
        "relojes": {
            "diseno": {
                "valor": "2026-12-09T00:00:00Z",
                "procedencia": "FIXTURE",
                "fuente": "fixture sintético",
            },
            "captura": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
            "planificacion": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
            "ejecucion": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
        },
        "que_no_demuestra": ["No es un avance verificado en terreno."],
    }


def test_progress_cut_valido():
    assert contratos.errores("progress-cut-1", _corte()) == []


def test_progress_cut_acepta_parametros_sin_declarar():
    d = _corte()
    d["parametros"] = {"c3_dia_corte": None, "c3_distribucion_plan": None}
    assert contratos.errores("progress-cut-1", d) == []


@pytest.mark.parametrize(
    "mod",
    [
        lambda d: d.update(estado="NO_EVALUADO"),  # NO_EVALUADO exige global null
        lambda d: d.update(global_=None) or d.update({"global": None}),  # COMPLETO exige global
        lambda d: d["global"].update(real_declarado_pct=101),
        lambda d: d["global"].pop("peso_total_m"),
        lambda d: d["tareas"][0].update(estado="NO_EVALUADO"),  # sin motivos y con real_*
        lambda d: d["tareas"][0]["elementos"][0].update(id="minuscula"),
        lambda d: d["tareas"][0].update(peso_unidad="km"),
        lambda d: d["alertas"].append(
            {"codigo": "x", "severidad": "ERROR", "ref": "", "detalle": "d"}
        ),
        lambda d: d["alertas"].append(
            {"codigo": "OK", "severidad": "GRAVE", "ref": "", "detalle": "d"}
        ),
        lambda d: d["que_no_demuestra"].clear(),
        lambda d: d.pop("es_fixture"),
        lambda d: d["entradas"].update(route_sha256="abc"),
        lambda d: d.update(extra=1),
    ],
)
def test_progress_cut_negativos(mod):
    d = _corte()
    mod(d)
    assert contratos.errores("progress-cut-1", d)


def test_progress_cut_no_evaluado_valido():
    d = _corte()
    d["estado"] = "NO_EVALUADO"
    d["global"] = None
    t = d["tareas"][0]
    t.update(
        estado="NO_EVALUADO",
        motivos=["PESO_SIN_FUENTE"],
        real_declarado_pct=None,
        real_verificado_pct=None,
        programado_pct=None,
        desviacion_pct=None,
    )
    assert contratos.errores("progress-cut-1", d) == []
