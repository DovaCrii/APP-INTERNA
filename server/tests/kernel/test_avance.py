"""C3 (jej_kernel.avance): oráculo calculado aparte, determinismo y controles negativos. Todo FIXTURE."""

from __future__ import annotations

import ast
import copy
from pathlib import Path

import pytest
from jej_kernel import avance, contratos

from .helpers import route_v1

CRON = contratos.DIR_FIXTURES / "cronograma"
ORACULO = contratos.cargar_json(CRON / "avance_esperado_fx.json")
CSV = (CRON / "fx_cronograma.csv").read_text(encoding="utf-8")


def _tareas():
    return avance.leer_cronograma_csv(CSV)


def _calc(corte, *, tareas=None, route=None, params=None, decls=None, curva=()):
    return avance.calcular_avance(
        proyecto="FX-PROY",
        linea="FX-L1",
        design_version_numero=1,
        route=route or route_v1(),
        cronograma_sha256=avance.sha256_texto(CSV),
        tareas=_tareas() if tareas is None else tareas,
        parametros=copy.deepcopy(ORACULO["entradas"]["parametros"]) if params is None else params,
        declaraciones=copy.deepcopy(ORACULO["entradas"]["declaraciones"])
        if decls is None
        else decls,
        fecha_corte=corte,
        fechas_curva=list(curva),
        es_fixture=True,
    )


def _codigos(r):
    return {a["codigo"] for a in r["alertas"]}


def _tarea(r, tid):
    return next(t for t in r["tareas"] if t["id_externo"] == tid)


# --- igual al oráculo (5 casos) y válido contra progress-cut/1
@pytest.mark.parametrize(
    "caso",
    ORACULO["casos"],
    ids=lambda c: c["fecha_corte"] + ("-sin-metodo" if c.get("sin_metodo_de_distribucion") else ""),
)
def test_igual_al_oraculo(caso):
    params = copy.deepcopy(ORACULO["entradas"]["parametros"])
    if caso.get("sin_metodo_de_distribucion"):
        params["c3_distribucion_plan"] = None
    r = _calc(caso["fecha_corte"], params=params)
    assert contratos.errores("progress-cut-1", r) == []
    assert r["estado"] == caso["estado"]
    for k in (
        "peso_total_m",
        "programado_pct",
        "real_declarado_pct",
        "real_verificado_pct",
        "desviacion_pct",
    ):
        assert r["global"][k] == caso["global"][k], k
    for esperada in caso["tareas"]:
        t = _tarea(r, esperada["id_externo"])
        for k in (
            "longitud_derivada_m",
            "programado_pct",
            "real_declarado_pct",
            "real_verificado_pct",
            "desviacion_pct",
        ):
            assert t[k] == esperada[k], (esperada["id_externo"], k)


def test_curva_igual_al_oraculo():
    fechas = [p["fecha"] for p in ORACULO["curva_esperada"]]
    r = _calc("2026-12-25", curva=fechas[::-1] + fechas)
    assert r["curva"] == ORACULO["curva_esperada"]


def test_peso_declarado_y_longitud_derivada_se_muestran_sin_juicio():
    t = _tarea(_calc("2026-12-18"), "FX-T1")
    assert t["peso_valor"] == 40.0 and t["longitud_derivada_m"] != 40.0
    assert "PESO_TAREA_DISCREPA" not in _codigos(_calc("2026-12-18"))


def test_declarado_no_es_verificado_y_el_mismo_declarante_no_verifica():
    r = _calc("2026-12-18")
    els = {e["id"]: e for e in _tarea(r, "FX-T1")["elementos"]}
    assert els["FX-L1-S01"]["verificado"] is True  # verificó U-0003, declaró U-0002
    assert (
        els["FX-L1-S02"]["completado"] and not els["FX-L1-S02"]["verificado"]
    )  # verificó el mismo declarante
    assert els["FX-L1-S03"]["completado"] and not els["FX-L1-S03"]["verificado"]
    assert els["FX-L1-S04"]["completado"] is False  # declarado el 19 dic, después del corte
    assert "VERIFICADOR_IGUAL_DECLARANTE" in _codigos(r)


def test_verificacion_posterior_al_corte_no_cuenta():
    r = _calc("2026-12-23")  # S06 se verifica el 24 dic
    s06 = next(e for e in _tarea(r, "FX-T2")["elementos"] if e["id"] == "FX-L1-S06")
    assert s06["completado"] and not s06["verificado"]


def test_ultimo_evento_manda_y_se_puede_deshacer():
    decls = copy.deepcopy(ORACULO["entradas"]["declaraciones"])
    decls.append(
        {
            "tramo_id": "FX-L1-S01",
            "completado": False,
            "fecha_declaracion": "2026-12-17",
            "declarado_por": "U-0002",
            "verificado_por": None,
            "fecha_verificacion": None,
        }
    )
    r = _calc("2026-12-18", decls=decls)
    assert not next(e for e in _tarea(r, "FX-T1")["elementos"] if e["id"] == "FX-L1-S01")[
        "completado"
    ]
    r16 = _calc("2026-12-16", decls=decls)  # antes de deshacer sigue completado
    assert next(e for e in _tarea(r16, "FX-T1")["elementos"] if e["id"] == "FX-L1-S01")[
        "completado"
    ]


# --- determinismo
def test_determinista_tres_corridas_mismo_hash():
    hs = {
        avance.hash_resultado(_calc("2026-12-25", curva=["2026-12-11", "2026-12-18", "2026-12-25"]))
        for _ in range(3)
    }
    assert len(hs) == 1


def test_no_depende_del_orden_de_entrada():
    d = copy.deepcopy(ORACULO["entradas"]["declaraciones"])
    a = _calc("2026-12-25", decls=d, tareas=_tareas())
    b = _calc("2026-12-25", decls=d[::-1], tareas=_tareas()[::-1])
    assert avance.hash_resultado(a) == avance.hash_resultado(b)


# --- NO_EVALUADO y alertas (negativos)
def test_sin_metodo_declarado_programado_es_no_evaluado_pero_real_se_calcula():
    p = copy.deepcopy(ORACULO["entradas"]["parametros"])
    del p["c3_distribucion_plan"]
    r = _calc("2026-12-18", params=p)
    assert r["global"]["programado_pct"] is None and r["global"]["desviacion_pct"] is None
    assert r["global"]["real_declarado_pct"] > 0


def test_metodo_sin_fuente_cuenta_como_sin_metodo():
    p = copy.deepcopy(ORACULO["entradas"]["parametros"])
    p["c3_distribucion_plan"]["fuente"] = " "
    assert _calc("2026-12-18", params=p)["global"]["programado_pct"] is None


def test_unidad_kg_no_admitida_y_el_global_queda_parcial():
    t = _tareas()
    t[0]["peso_unidad"] = "kg"
    r = _calc("2026-12-25", tareas=t)
    assert (
        _tarea(r, "FX-T1")["estado"] == "NO_EVALUADO"
        and "UNIDAD_NO_ADMITIDA" in _tarea(r, "FX-T1")["motivos"]
    )
    assert r["estado"] == "PARCIAL" and r["global"]["peso_total_m"] == 70.0
    assert r["global"]["tareas_no_evaluadas"] == ["FX-T1"]
    assert contratos.errores("progress-cut-1", r) == []


def test_peso_sin_fuente_o_no_positivo():
    t = _tareas()
    t[0]["fuente"] = " "
    t[1]["peso_valor"] = 0.0
    r = _calc("2026-12-25", tareas=t)
    assert {"PESO_SIN_FUENTE", "PESO_NO_POSITIVO"} <= _codigos(r)
    assert r["estado"] == "NO_EVALUADO" and r["global"] is None and r["curva"] == []
    assert contratos.errores("progress-cut-1", r) == []


def test_tarea_sin_elementos():
    t = _tareas()
    t[1]["consulta_elementos"] = ""
    r = _calc("2026-12-25", tareas=t)
    assert "TAREA_SIN_ELEMENTOS" in _codigos(r) and _tarea(r, "FX-T2")["estado"] == "NO_EVALUADO"
    assert "ELEMENTO_SIN_TAREA" in _codigos(r)  # S05..S11 quedaron sin tarea


def test_vinculo_huerfano_y_declaracion_huerfana():
    t = _tareas()
    t[0]["consulta_elementos"] = "ids:FX-L1-S01|FX-L1-S12"
    d = copy.deepcopy(ORACULO["entradas"]["declaraciones"]) + [
        {
            "tramo_id": "FX-L1-S99",
            "completado": True,
            "fecha_declaracion": "2026-12-15",
            "declarado_por": "U-0002",
            "verificado_por": None,
            "fecha_verificacion": None,
        }
    ]
    r = _calc("2026-12-25", tareas=t, decls=d)
    assert {a["ref"] for a in r["alertas"] if a["codigo"] == "ELEMENTO_HUERFANO"} == {"FX-L1-S12"}
    assert {a["ref"] for a in r["alertas"] if a["codigo"] == "AVANCE_HUERFANO"} == {"FX-L1-S99"}
    assert _tarea(r, "FX-T1")["estado"] == "NO_EVALUADO"


def test_elemento_en_varias_tareas_deja_ambas_sin_evaluar():
    t = _tareas()
    t[1]["consulta_elementos"] = "tramo:FX-L1-S04..S07"
    r = _calc("2026-12-25", tareas=t)
    assert {a["ref"] for a in r["alertas"] if a["codigo"] == "ELEMENTO_EN_VARIAS_TAREAS"} == {
        "FX-L1-S04"
    }
    assert r["estado"] == "NO_EVALUADO"


def test_solo_se_vinculan_tramos():
    t = _tareas()
    t[0]["consulta_elementos"] = "ids:FX-L1-SP1|FX-L1-S01"
    assert "ELEMENTO_NO_TRAMO" in _codigos(_calc("2026-12-25", tareas=t))


def test_declaraciones_mal_formadas_no_se_cuentan():
    base = {
        "tramo_id": "FX-L1-S01",
        "completado": True,
        "fecha_declaracion": "2026-12-15",
        "declarado_por": "U-0002",
        "verificado_por": None,
        "fecha_verificacion": None,
    }
    malas = [
        {**base, "completado": "si"}, {**base, "fecha_declaracion": None}, {**base, "declarado_por": ""},
        {**base, "verificado_por": "U-0003"}, {**base, "verificado_por": "U-0003", "fecha_verificacion": "2026-12-01"},
    ]  # fmt: skip
    r = _calc("2026-12-25", decls=malas)
    assert [a["codigo"] for a in r["alertas"]].count("DECLARACION_INVALIDA") == 5
    assert r["global"]["real_declarado_pct"] == 0.0


def test_relojes_y_que_no_demuestra():
    r = _calc("2026-12-25")
    assert (
        r["relojes"]["ejecucion"]["valor"] == "2026-12-23T00:00:00Z"
        and r["relojes"]["ejecucion"]["procedencia"] == "FIXTURE"
    )
    assert r["relojes"]["planificacion"]["procedencia"] == "NO_APLICA"
    assert r["que_no_demuestra"]


# --- dia de corte
def test_dia_corte():
    p = ORACULO["entradas"]["parametros"]["c3_dia_corte"]
    assert avance.dia_corte_invalido("2026-12-18", p) is None  # viernes
    assert "no cae" in avance.dia_corte_invalido("2026-12-17", p)
    assert "Sin día de corte" in avance.dia_corte_invalido("2026-12-18", None)
    assert avance.dia_corte_invalido("no-fecha", p)


# --- CSV todo o nada
def test_csv_fixture_carga():
    assert [t["id_externo"] for t in _tareas()] == ["FX-T1", "FX-T2"]


def test_csv_con_filas_malas_no_carga_ninguna_e_informa_todas():
    with pytest.raises(contratos.ContratoInvalido) as e:
        avance.leer_cronograma_csv((CRON / "fx_cronograma_neg.csv").read_text(encoding="utf-8"))
    filas = {int(x.split(":")[0].split()[1]) for x in e.value.errores}
    assert filas == {3, 4, 5, 6, 7}  # la fila 2 es buena y aun así no se carga


@pytest.mark.parametrize(
    "mod",
    [
        lambda s: s.replace("id_externo;", "id;", 1),
        lambda s: s.replace("tramo:FX-L1-S01..S04", "todos", 1),
        lambda s: s.replace("tramo:FX-L1-S01..S04", "tramo:FX-L1-S04..S01", 1),
        lambda s: s.replace("2026-12-18", "2026-12-10", 1),
        lambda s: s.replace("FX-T2;", "FX-T1;", 1),
        lambda s: s.replace("40.0", "abc", 1),
        lambda s: s.replace(";m;", ";km;", 1),
        lambda s: s.replace(";FIXTURE\n", ";\n", 1),
    ],
)
def test_csv_rechaza_variantes(mod):
    with pytest.raises(contratos.ContratoInvalido):
        avance.leer_cronograma_csv(mod(CSV))


def test_csv_acepta_bom():
    assert len(avance.leer_cronograma_csv("﻿" + CSV)) == 2


def test_aislamiento_solo_importa_kernel_y_stdlib():
    mods = set()
    for n in ast.walk(ast.parse(Path(avance.__file__).read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            mods.add(n.module.split(".")[0])
    assert mods <= {"__future__", "csv", "hashlib", "io", "json", "math", "datetime", "jej_kernel"}
