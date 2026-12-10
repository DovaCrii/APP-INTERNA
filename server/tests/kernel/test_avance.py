"""C3: avance físico ponderado por longitud (jej_kernel.avance). Todo FIXTURE sintético."""

from __future__ import annotations

import ast
import copy
import json
from pathlib import Path

import pytest
from jej_kernel import avance, contratos

from .helpers import route_v1

DIR = Path(__file__).parent / "fixtures_avance"
CSV = contratos.DIR_FIXTURES / "cronograma" / "fx_cronograma.csv"
FUENTE = "FIXTURE avance sintético"


def _carga(nombre: str) -> dict:
    return json.loads((DIR / nombre).read_text(encoding="utf-8"))


def _tareas() -> list[dict]:
    return avance.leer_cronograma_csv(CSV.read_text(encoding="utf-8"))


def _calc(corte: str, *, tareas=None, pesos=None, decls=None, curva=(), route=None) -> dict:
    return avance.calcular_avance(
        tareas=_tareas() if tareas is None else tareas,
        route=route_v1() if route is None else route,
        pesos=_carga("pesos_fx.json")["pesos"] if pesos is None else pesos,
        declaraciones=_carga("declaraciones_fx.json")["declaraciones"] if decls is None else decls,
        fecha_corte=corte,
        fechas_curva=list(curva),
        distribucion="LINEAL_DIAS",
        fuente_avance=FUENTE,
        es_fixture=True,
    )


def _codigos(res: dict) -> set[str]:
    return {a["codigo"] for a in res["alertas"]}


def _tarea(res: dict, tid: str) -> dict:
    return next(t for t in res["tareas"] if t["id_externo"] == tid)


# --- tres casos contra cálculo hecho a mano (pesos 10 m por tramo; T1 40 m, T2 70 m, total 110 m)
def test_caso_1_corte_a_mitad_de_t1():
    # T1 14-18 dic (5 días): al 16 -> 3/5; programado = 0,6*40/110 = 24/110.
    # Declarado al 16: S01=1, S02=1, S03=0,5 -> 25/110. Con evidencia: solo S01 -> 10/110.
    r = _calc("2026-12-16")
    g = r["global"]
    assert g["peso_m"] == 110.0
    assert g["programado_pct"] == pytest.approx(24 / 110 * 100, abs=5e-5)
    assert g["real_declarado_pct"] == pytest.approx(25 / 110 * 100, abs=5e-5)
    assert g["real_con_evidencia_pct"] == pytest.approx(10 / 110 * 100, abs=5e-5)
    assert g["desviacion_pts"] == pytest.approx(1 / 110 * 100, abs=1e-4)
    t1 = _tarea(r, "FX-T1")
    assert (t1["programado_pct"], t1["real_declarado_pct"], t1["real_con_evidencia_pct"]) == (
        60.0,
        62.5,
        25.0,
    )
    assert t1["retraso_dias"] == 0
    estados = {e["id"]: e["estado_evidencia"] for e in t1["elementos"]}
    assert estados == {
        "FX-L1-S01": "CON_EVIDENCIA",
        "FX-L1-S02": "DECLARADO_SIN_EVIDENCIA",
        "FX-L1-S03": "DECLARADO_SIN_EVIDENCIA",
        "FX-L1-S04": "SIN_DECLARACION",
    }
    assert "DECLARADO_SIN_EVIDENCIA" in _codigos(r)
    assert r["estado"] == "COMPLETO"


def test_caso_2_fin_de_plan_con_atraso_en_t2():
    # Todo programado (100 %). Real: T1 completa (40) + S05..S08 de T2 (40) = 80/110. Todo con evidencia.
    r = _calc("2026-12-28")
    g = r["global"]
    assert g["programado_pct"] == 100.0
    assert g["real_declarado_pct"] == pytest.approx(80 / 110 * 100, abs=5e-5)
    assert g["real_con_evidencia_pct"] == g["real_declarado_pct"]
    assert g["desviacion_pts"] == pytest.approx(-30 / 110 * 100, abs=1e-4)
    t2 = _tarea(r, "FX-T2")
    assert t2["real_declarado_pct"] == pytest.approx(40 / 70 * 100, abs=5e-5)
    assert t2["retraso_dias"] == 4  # fin_plan 24 dic, corte 28 dic
    assert _tarea(r, "FX-T1")["retraso_dias"] == 0
    # la última declaración con fecha manda: S02 pasó a tener evidencia el 18 dic
    s02 = next(e for e in _tarea(r, "FX-T1")["elementos"] if e["id"] == "FX-L1-S02")
    assert s02["estado_evidencia"] == "CON_EVIDENCIA"


def test_caso_3_corte_antes_del_inicio_ignora_declaraciones_posteriores():
    r = _calc("2026-12-13")
    g = r["global"]
    assert (g["programado_pct"], g["real_declarado_pct"], g["real_con_evidencia_pct"]) == (
        0.0,
        0.0,
        0.0,
    )
    assert g["desviacion_pts"] == 0.0
    assert r["relojes"]["ejecucion"]["valor"] is None
    assert r["relojes"]["ejecucion"]["procedencia"] == "NO_APLICA"


def test_curva_programada_vs_real_a_mano():
    r = _calc("2026-12-18", curva=["2026-12-18", "2026-12-14", "2026-12-18"])
    assert [p["fecha"] for p in r["curva"]] == ["2026-12-14", "2026-12-18"]
    p14, p18 = r["curva"]
    # 14 dic: T1 1/5 -> 8/110; sin declaraciones.
    assert p14["programado_pct"] == pytest.approx(8 / 110 * 100, abs=5e-5)
    assert p14["real_declarado_pct"] == 0.0
    # 18 dic: T1 completa -> 40/110; real: S01..S04 completos -> 40/110.
    assert p18["programado_pct"] == pytest.approx(40 / 110 * 100, abs=5e-5)
    assert p18["real_declarado_pct"] == pytest.approx(40 / 110 * 100, abs=5e-5)
    assert p18["real_con_evidencia_pct"] == p18["real_declarado_pct"]
    assert r["relojes"]["ejecucion"]["procedencia"] == "FIXTURE"
    assert r["relojes"]["ejecucion"]["valor"] == "2026-12-18T00:00:00Z"
    assert (
        contratos.errores_ref(
            "urn:jej:schema:common:1#/$defs/fecha_con_procedencia", r["relojes"]["ejecucion"]
        )
        == []
    )


def test_determinista_tres_corridas_mismo_hash():
    hashes = {
        avance.hash_resultado(_calc("2026-12-28", curva=["2026-12-14", "2026-12-21", "2026-12-28"]))
        for _ in range(3)
    }
    assert len(hashes) == 1


def test_resultado_no_depende_del_orden_de_entrada():
    d = _carga("declaraciones_fx.json")["declaraciones"]
    a = _calc("2026-12-28", decls=d, tareas=_tareas())
    b = _calc("2026-12-28", decls=list(reversed(d)), tareas=list(reversed(_tareas())))
    # el orden de declaraciones con la misma fecha puede cambiar el desempate; aquí no hay empates
    assert avance.hash_resultado(a) == avance.hash_resultado(b)


# --- negativos
def test_peso_sin_fuente_no_evalua_la_tarea_y_global_parcial():
    pesos = copy.deepcopy(_carga("pesos_fx.json")["pesos"])
    pesos["FX-L1-S03"]["fuente"] = "  "
    r = _calc("2026-12-28", pesos=pesos)
    assert _tarea(r, "FX-T1")["estado"] == "NO_EVALUADO"
    assert "PESO_SIN_FUENTE" in _tarea(r, "FX-T1")["motivos"]
    assert "PESO_SIN_FUENTE" in _codigos(r)
    assert r["estado"] == "PARCIAL"
    assert r["tareas_no_evaluadas"] == ["FX-T1"]
    assert r["global"]["peso_m"] == 70.0  # solo T2: nada se completa con un valor por defecto
    assert r["global"]["real_declarado_pct"] == pytest.approx(40 / 70 * 100, abs=5e-5)


def test_peso_ausente_unidad_o_valor_invalido():
    pesos = copy.deepcopy(_carga("pesos_fx.json")["pesos"])
    del pesos["FX-L1-S01"]
    pesos["FX-L1-S02"]["unidad"] = "kg"
    pesos["FX-L1-S03"]["valor"] = 0
    r = _calc("2026-12-28", pesos=pesos)
    assert {"PESO_SIN_DECLARAR", "PESO_UNIDAD_NO_M", "PESO_NO_POSITIVO"} <= _codigos(r)
    assert _tarea(r, "FX-T1")["estado"] == "NO_EVALUADO"


def test_sin_ningun_peso_todo_es_no_evaluado():
    r = _calc("2026-12-28", pesos={})
    assert r["estado"] == "NO_EVALUADO"
    assert r["global"] is None
    assert r["curva"] == []


def test_tarea_sin_elementos():
    tareas = _tareas()
    tareas[1]["consulta_elementos"] = ""
    r = _calc("2026-12-28", tareas=tareas)
    assert "TAREA_SIN_ELEMENTOS" in _codigos(r)
    assert _tarea(r, "FX-T2")["estado"] == "NO_EVALUADO"
    assert r["estado"] == "PARCIAL"


def test_elemento_huerfano_en_tarea_y_declaracion():
    tareas = _tareas()
    tareas[0]["consulta_elementos"] = "tramo:FX-L1-S01..S04,FX-L1-S12"
    decls = _carga("declaraciones_fx.json")["declaraciones"] + [
        {"id": "FX-L1-S99", "completado": 1.0, "fecha_declaracion": "2026-12-15", "evidencia": None}
    ]
    r = _calc("2026-12-28", tareas=tareas, decls=decls)
    huerfanos = {a["ref"] for a in r["alertas"] if a["codigo"] == "ELEMENTO_HUERFANO"}
    assert huerfanos == {"FX-L1-S12"}
    assert {a["ref"] for a in r["alertas"] if a["codigo"] == "AVANCE_HUERFANO"} == {"FX-L1-S99"}
    assert _tarea(r, "FX-T1")["estado"] == "NO_EVALUADO"


def test_elementos_del_route_sin_tarea_se_alertan():
    r = _calc("2026-12-28", tareas=_tareas()[:1])
    sin = {a["ref"] for a in r["alertas"] if a["codigo"] == "ELEMENTO_SIN_TAREA"}
    assert {f"FX-L1-S{i:02d}" for i in range(5, 12)} <= sin
    assert "FX-L1-S01" not in sin


def test_elemento_en_dos_tareas_no_se_cuenta_dos_veces():
    tareas = _tareas()
    tareas[1]["consulta_elementos"] = "tramo:FX-L1-S04..S07"
    r = _calc("2026-12-28", tareas=tareas)
    assert {a["ref"] for a in r["alertas"] if a["codigo"] == "ELEMENTO_EN_VARIAS_TAREAS"} == {
        "FX-L1-S04"
    }
    assert r["estado"] == "NO_EVALUADO"


def test_consulta_invalida_y_tipo_distinto():
    tareas = _tareas()
    tareas[0]["consulta_elementos"] = "tramo:FX-L1-S04..S01"
    tareas[1]["consulta_elementos"] = "soporte:FX-L1-S05"
    r = _calc("2026-12-28", tareas=tareas)
    assert "CONSULTA_INVALIDA" in _codigos(r)
    assert "ELEMENTO_TIPO_DISTINTO" in _codigos(r)


def test_declaraciones_invalidas_no_se_cuentan():
    decls = [
        {
            "id": "FX-L1-S01",
            "completado": 1.5,
            "fecha_declaracion": "2026-12-15",
            "evidencia": None,
        },
        {"id": "FX-L1-S02", "completado": 1.0, "fecha_declaracion": None, "evidencia": None},
        {
            "id": "FX-L1-S03",
            "completado": float("nan"),
            "fecha_declaracion": "2026-12-15",
            "evidencia": None,
        },
    ]
    r = _calc("2026-12-28", decls=decls)
    assert {"DECLARACION_INVALIDA", "DECLARACION_SIN_FECHA"} <= _codigos(r)
    assert r["global"]["real_declarado_pct"] == 0.0


def test_evidencia_con_fecha_posterior_al_corte_no_vale():
    decls = [
        {
            "id": "FX-L1-S01",
            "completado": 1.0,
            "fecha_declaracion": "2026-12-15",
            "evidencia": {"fecha": "2026-12-20", "ref": "FX-FOTO-X"},
        }
    ]
    r = _calc("2026-12-16", decls=decls)
    assert r["global"]["real_declarado_pct"] > 0
    assert r["global"]["real_con_evidencia_pct"] == 0.0


def test_distribucion_y_fuente_obligatorias():
    with pytest.raises(ValueError):
        avance.calcular_avance(
            tareas=_tareas(),
            route=route_v1(),
            pesos={},
            declaraciones=[],
            fecha_corte="2026-12-16",
            fechas_curva=[],
            distribucion="S",
            fuente_avance=FUENTE,
            es_fixture=True,
        )
    with pytest.raises(ValueError):
        avance.calcular_avance(
            tareas=_tareas(),
            route=route_v1(),
            pesos={},
            declaraciones=[],
            fecha_corte="2026-12-16",
            fechas_curva=[],
            distribucion="LINEAL_DIAS",
            fuente_avance=" ",
            es_fixture=True,
        )


def test_discrepancia_de_peso_de_tarea_es_aviso():
    tareas = _tareas()
    tareas[0]["peso_valor"] = 41.0
    r = _calc("2026-12-28", tareas=tareas)
    assert {a["ref"] for a in r["alertas"] if a["codigo"] == "PESO_TAREA_DISCREPA"} == {"FX-T1"}
    assert _tarea(r, "FX-T1")["estado"] == "EVALUADO"


# --- CSV y utilidades
def test_leer_csv_fixture():
    t = _tareas()
    assert [x["id_externo"] for x in t] == ["FX-T1", "FX-T2"]
    assert t[1]["predecesoras"] == ["FX-T1"] and t[0]["peso_valor"] == 40.0


@pytest.mark.parametrize(
    "mod",
    [
        lambda s: s.replace("id_externo;", "id;", 1),
        lambda s: s.replace("2026-12-18", "2026-12-10", 1),
        lambda s: s.replace("FX-T2;", "FX-T1;", 1),
        lambda s: s.replace("40.0", "abc", 1),
        lambda s: s.replace("2026-12-14", "no-fecha", 1),
        lambda s: s.replace(";m;", ";km;", 1),
        lambda s: s.replace(";FIXTURE\n", ";\n", 1),
    ],
)
def test_leer_csv_rechaza_filas_invalidas(mod):
    with pytest.raises(contratos.ContratoInvalido):
        avance.leer_cronograma_csv(mod(CSV.read_text(encoding="utf-8")))


def test_leer_csv_acepta_bom():
    assert len(avance.leer_cronograma_csv("﻿" + CSV.read_text(encoding="utf-8"))) == 2


def test_expandir_consulta():
    el, er = avance.expandir_consulta("tramo:FX-L1-S01..S03,FX-L1-S09|soporte:FX-L1-SP1")
    assert er == []
    assert el == [
        ("tramo", "FX-L1-S01"), ("tramo", "FX-L1-S02"), ("tramo", "FX-L1-S03"),
        ("tramo", "FX-L1-S09"), ("soporte", "FX-L1-SP1"),
    ]  # fmt: skip
    assert avance.expandir_consulta("") == ([], [])
    assert avance.expandir_consulta("zzz:A")[1] and avance.expandir_consulta("tramo:A1..B3")[1]


def test_fechas_semanales():
    assert avance.fechas_semanales("2026-12-10", "2026-12-31", 4) == [
        "2026-12-11",
        "2026-12-18",
        "2026-12-25",
    ]
    with pytest.raises(ValueError):
        avance.fechas_semanales("2026-12-10", "2026-12-31", 7)


def test_aislamiento_avance_solo_importa_kernel_y_stdlib():
    src = (Path(avance.__file__)).read_text(encoding="utf-8")
    mods = set()
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            mods.add(n.module.split(".")[0])
    assert mods <= {"__future__", "csv", "hashlib", "io", "json", "math", "datetime", "jej_kernel"}
