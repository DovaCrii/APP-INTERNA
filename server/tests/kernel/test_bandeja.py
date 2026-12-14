import ast
import itertools
from datetime import date, timedelta
from pathlib import Path

import pytest
from jej_kernel import bandeja

HOY = date(2026, 12, 10)


def _i(n, estado, vence):
    return {"id": f"INC-{n:06d}", "estado": estado, "vence": vence}


def test_un_caso_por_tramo_con_hoy_inyectado():
    inc = [
        _i(1, "ABIERTA", "2026-12-07"),  # vencida hace 3 días
        _i(2, "EN_CURSO", "2026-12-10"),  # hoy
        _i(3, "ABIERTA", "2026-12-11"),  # +1
        _i(4, "ABIERTA", "2026-12-17"),  # +7: último de próximos
        _i(5, "ABIERTA", "2026-12-18"),  # +8: más adelante
        _i(6, "ABIERTA", None),
        _i(7, "RESUELTA", "2026-12-01"),  # por verificar aunque esté vencida
        _i(8, "RESUELTA", None),
    ]
    r = bandeja.clasificar(inc, HOY)
    t = {k: v["ids"] for k, v in r["tramos"].items()}
    assert t == {
        "VENCIDAS": ["INC-000001"],
        "VENCE_HOY": ["INC-000002"],
        "PROXIMOS_7": ["INC-000003", "INC-000004"],
        "MAS_ADELANTE": ["INC-000005"],
        "SIN_FECHA": ["INC-000006"],
        "POR_VERIFICAR": ["INC-000007", "INC-000008"],
    }
    assert r["total"] == 8 and r["excluidas"] == 0


def test_mas_400_dias_va_a_mas_adelante_sin_techo():
    lejos = (HOY + timedelta(days=401)).isoformat()
    r = bandeja.clasificar([_i(1, "ABIERTA", lejos), _i(2, "ABIERTA", "2099-01-01")], HOY)
    assert r["tramos"]["MAS_ADELANTE"]["n"] == 2


def test_cerradas_y_descartadas_no_entran_y_la_suma_cuadra():
    inc = [_i(1, "CERRADA", "2026-12-01"), _i(2, "DESCARTADA", None), _i(3, "ABIERTA", None)]
    r = bandeja.clasificar(inc, HOY)
    assert r["total"] == 1 and r["excluidas"] == 2
    assert sum(t["n"] for t in r["tramos"].values()) == r["total"]


def test_suma_de_tramos_es_el_total_para_todas_las_combinaciones():
    estados = ("ABIERTA", "EN_CURSO", "RESUELTA", "CERRADA", "DESCARTADA")
    vences = (
        None,
        "2026-12-09",
        "2026-12-10",
        "2026-12-12",
        "2026-12-17",
        "2026-12-18",
        "2028-01-01",
    )
    inc = [_i(n, e, v) for n, (e, v) in enumerate(itertools.product(estados, vences), start=1)]
    r = bandeja.clasificar(inc, HOY)
    assert sum(t["n"] for t in r["tramos"].values()) == r["total"] == 3 * len(vences)
    assert r["excluidas"] == 2 * len(vences)
    todos = [i for t in r["tramos"].values() for i in t["ids"]]
    assert len(todos) == len(set(todos))  # tramos excluyentes


def test_bandeja_vacia_tramos_en_cero():
    r = bandeja.clasificar([], HOY)
    assert r["total"] == 0 and all(t["n"] == 0 for t in r["tramos"].values())
    assert set(r["tramos"]) == set(bandeja.TRAMOS)


def test_cambia_con_hoy():
    inc = [_i(1, "ABIERTA", "2026-12-12")]
    assert bandeja.clasificar(inc, date(2026, 12, 12))["tramos"]["VENCE_HOY"]["n"] == 1
    assert bandeja.clasificar(inc, date(2026, 12, 13))["tramos"]["VENCIDAS"]["n"] == 1


def test_orden_por_vence_y_luego_id_y_determinista():
    inc = [
        _i(9, "ABIERTA", "2026-12-05"),
        _i(2, "ABIERTA", "2026-12-08"),
        _i(1, "ABIERTA", "2026-12-05"),
    ]
    a = bandeja.clasificar(inc, HOY)
    b = bandeja.clasificar(inc[::-1], HOY)
    assert a == b and a["tramos"]["VENCIDAS"]["ids"] == ["INC-000001", "INC-000009", "INC-000002"]


@pytest.mark.parametrize(
    ("vence", "texto"),
    [
        ("2026-12-07", "Vencida hace 3 días"),
        ("2026-12-09", "Vencida hace 1 día"),
        ("2026-12-10", "Vence hoy"),
        ("2026-12-11", "Vence en 1 día (11-12-2026)"),
        ("2026-12-15", "Vence en 5 días (15-12-2026)"),
        (None, "Sin fecha"),
        (date(2026, 12, 12), "Vence en 2 días (12-12-2026)"),
    ],
)
def test_texto_de_vencimiento(vence, texto):
    assert bandeja.texto_vencimiento(vence, HOY) == texto


def test_hoy_no_se_lee_del_reloj():
    fuente = Path(bandeja.__file__).read_text(encoding="utf-8")
    assert "today(" not in fuente and "now(" not in fuente
    mods = {
        n.module.split(".")[0]
        for n in ast.walk(ast.parse(fuente))
        if isinstance(n, ast.ImportFrom) and n.module
    }
    assert mods <= {"__future__", "datetime"}
