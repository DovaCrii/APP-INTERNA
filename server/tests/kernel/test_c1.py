import pytest
from jej_kernel import comparar, contratos

from . import helpers as h

ESP = h.cargar("c1_esperado_v1_v2.json")
TOL = ESP["tolerancia_desplazamiento_mm"]


def _v2():
    return h.aplicar_mods(h.route_v1(), h.cargar("linea_fx_v2.mods.json")["mods"])


def _comparar(a=None, b=None, tol=10.0):
    return comparar.comparar_c1(a or h.route_v1(), b or _v2(), tol, "FIXTURE", "v1", "v2")


def test_c1_categorias_exactas():
    c = _comparar()
    por_cat: dict[str, list] = {}
    for r in c["resultados"]:
        por_cat.setdefault(r["categoria"], []).append(r)
    for cat in ("AGREGADO", "QUITADO", "DESPLAZADO", "MODIFICADO"):
        esperados = ESP[cat]
        reales = por_cat.get(cat, [])
        assert [r["elemento_id"] for r in reales] == sorted(e[0] for e in esperados)
        for e in esperados:
            r = next(x for x in reales if x["elemento_id"] == e[0])
            assert r["clase_elemento"] == e[1]
            if e[2] is None:
                assert r["desplazamiento_mm"] is None
            else:
                assert r["desplazamiento_mm"] == pytest.approx(e[2], abs=TOL)
            if len(e) > 3:
                assert r["cambios_atributos"] == e[3]
    assert sorted(r["elemento_id"] for r in por_cat["SIN_CAMBIO"]) == sorted(ESP["SIN_CAMBIO_ids"])
    assert c["resumen"] == ESP["resumen"]


def test_c1_salida_valida_contra_esquema():
    contratos.validar("comparison-1", _comparar())


def test_c1_incluye_que_no_demuestra_y_sha_de_entradas():
    c = _comparar()
    assert c["que_no_demuestra"]
    assert c["entradas"]["a"]["route_sha256"] != c["entradas"]["b"]["route_sha256"]


def test_c1_identicos_todo_sin_cambio():
    c = _comparar(h.route_v1(), h.route_v1())
    assert c["resumen"]["sin_cambio"] == len(c["resultados"])
    assert all(r["desplazamiento_mm"] == 0 for r in c["resultados"])


def test_c1_tolerancia_decide_desplazado():
    # Con tolerancia 60 mm el movimiento de 50 mm deja de ser DESPLAZADO.
    c = _comparar(tol=60.0)
    assert c["resumen"]["desplazado"] == 0
    assert c["resumen"]["sin_cambio"] == 24
    # Y con 0,001 mm cualquier movimiento cuenta.
    assert _comparar(tol=0.001)["resumen"]["desplazado"] == 3
