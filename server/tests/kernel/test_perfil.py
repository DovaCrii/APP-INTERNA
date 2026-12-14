import copy
import hashlib
import math

import pytest
from jej_kernel import contratos, perfil, ruta

LFX = contratos.DIR_FIXTURES / "linea_fx"
ROUTE = contratos.cargar_json(LFX / "linea_fx_v1.route.json")
GOLDEN = contratos.cargar_json(LFX / "perfil_esperado_fx.json")
TOL_EL_M = 0.001  # FIXTURE: EL ±1 mm (ficha T8 de la v3.1)
TOL_PEND_PCT = 0.01  # FIXTURE: pendiente ±0,01 % (ficha T8 de la v3.1)


def _comparar(obtenido, esperado, ruta_="", tol=TOL_EL_M):
    """Lista de diferencias; números en m con tolerancia (pendiente con la suya), el resto exacto."""
    if isinstance(esperado, dict):
        if set(obtenido) != set(esperado):
            return [f"{ruta_}: claves distintas"]
        return [
            d for k in esperado for d in _comparar(obtenido[k], esperado[k], f"{ruta_}/{k}", tol)
        ]
    if isinstance(esperado, list):
        if len(obtenido) != len(esperado):
            return [f"{ruta_}: largo distinto"]
        return [
            d
            for i, (o, e) in enumerate(zip(obtenido, esperado, strict=True))
            for d in _comparar(o, e, f"{ruta_}[{i}]", tol)
        ]
    if isinstance(esperado, float) or isinstance(obtenido, float):
        if esperado is None or obtenido is None:
            return [] if esperado is obtenido else [f"{ruta_}: {obtenido} != {esperado}"]
        t = TOL_PEND_PCT if ruta_.endswith("pendiente_pct") else tol
        return [] if abs(obtenido - esperado) <= t else [f"{ruta_}: {obtenido} != {esperado}"]
    return [] if obtenido == esperado else [f"{ruta_}: {obtenido} != {esperado}"]


def _sha(p):
    return hashlib.sha256(perfil.serializar(p).encode("utf-8")).hexdigest()


def test_golden_valida_el_contrato_y_coincide():
    p = perfil.calcular(ROUTE)
    contratos.validar("profile-view-1", p)
    assert _comparar(p, GOLDEN) == []


def test_once_envolventes_calculadas_en_el_mismo_orden_que_los_tramos():
    p = perfil.calcular(ROUTE)
    assert len(p["envolvente"]) == len(p["tramos"]) == 11
    assert all(e["estado"] == "CALCULADA" for e in p["envolvente"])
    assert [e["tramo"] for e in p["envolvente"]] == [t["id"] for t in p["tramos"]]


def test_estacion_total_igual_a_ruta():
    p = perfil.calcular(ROUTE)
    assert p["tramos"][-1]["estacion_hasta_m"] == ruta.estacion_total_m(ruta.estaciones(ROUTE))
    assert (
        p["nodos"][0]["estacion_m"] == 0.0
        and p["nodos"][-1]["estacion_m"] == p["tramos"][-1]["estacion_hasta_m"]
    )


def test_oraculo_independiente_por_tramo():
    """Recalcula con math directo desde los nodos crudos (sin ruta.py)."""
    nodos = {n["id"]: n for n in ROUTE["nodos"]}
    p = perfil.calcular(ROUTE)
    acum = 0.0
    for t, e in zip(p["tramos"], p["envolvente"], strict=True):
        a, b = nodos[t["desde"]], nodos[t["hasta"]]
        lh = math.hypot(b["e_m"] - a["e_m"], b["n_m"] - a["n_m"])
        dz = b["el_m"] - a["el_m"]
        l3 = math.hypot(lh, dz)
        assert t["estacion_desde_m"] == pytest.approx(acum, abs=1e-9)
        acum += l3
        assert t["estacion_hasta_m"] == pytest.approx(acum, abs=1e-9)
        assert t["pendiente_pct"] == pytest.approx(100 * dz / lh, abs=TOL_PEND_PCT)
        d = (t["od_mm"] / 2000.0) / math.cos(math.atan2(dz, lh))
        assert e["el_sup_desde_m"] == pytest.approx(a["el_m"] + d, abs=TOL_EL_M)
        assert e["el_inf_hasta_m"] == pytest.approx(b["el_m"] - d, abs=TOL_EL_M)


def test_componentes_y_soportes_por_estacion():
    p = perfil.calcular(ROUTE)
    v = p["componentes"][0]
    s09 = next(t for t in p["tramos"] if t["id"] == "FX-L1-S09")
    assert v["estacion_m"] == pytest.approx(s09["estacion_desde_m"] + 5.0, abs=1e-9)
    assert s09["el_desde_m"] >= v["el_m"] >= s09["el_hasta_m"]
    assert [x["estacion_m"] for x in p["soportes"]] == sorted(
        x["estacion_m"] for x in p["soportes"]
    )


def test_tres_corridas_mismo_sha():
    assert len({_sha(perfil.calcular(copy.deepcopy(ROUTE))) for _ in range(3)}) == 1


def test_el_orden_de_las_colecciones_de_entrada_no_cambia_el_perfil():
    r = copy.deepcopy(ROUTE)
    r["nodos"].reverse()
    r["soportes"].reverse()
    assert _sha(perfil.calcular(r)) == _sha(perfil.calcular(ROUTE))


def test_tramo_vertical_en_copia_en_memoria():
    r = copy.deepcopy(ROUTE)
    next(n for n in r["nodos"] if n["id"] == "FX-L1-N02")["e_m"] = 300000.0  # S01 pasa a vertical
    p = perfil.calcular(r)
    contratos.validar("profile-view-1", p)
    t, e = p["tramos"][0], p["envolvente"][0]
    assert t["pendiente_pct"] is None
    assert e["estado"] == "TRAMO_VERTICAL"
    assert all(
        e[k] is None
        for k in ("el_sup_desde_m", "el_sup_hasta_m", "el_inf_desde_m", "el_inf_hasta_m")
    )
    assert t["estacion_hasta_m"] == pytest.approx(0.1, abs=1e-9)
    assert all(x["estado"] == "CALCULADA" for x in p["envolvente"][1:])


def test_cadena_rota_no_devuelve_nada_parcial():
    r = copy.deepcopy(ROUTE)
    r["tramos"] = [t for t in r["tramos"] if t["id"] != "FX-L1-S05"]
    with pytest.raises(perfil.PerfilError) as exc:
        perfil.calcular(r)
    assert exc.value.codigo == "CADENA_ROTA"


def test_referencia_inexistente_se_rechaza():
    r = copy.deepcopy(ROUTE)
    r["tramos"][0]["hasta"] = "NO-EXISTE"
    with pytest.raises(perfil.PerfilError) as exc:
        perfil.calcular(r)
    assert exc.value.codigo == "ROUTE_INVALIDO"


def test_un_milimetro_en_un_nodo_cambia_el_golden():
    r = copy.deepcopy(ROUTE)
    next(n for n in r["nodos"] if n["id"] == "FX-L1-N08")["el_m"] += 0.001
    p = perfil.calcular(r)
    assert _sha(p) != _sha(GOLDEN)
    r2 = copy.deepcopy(ROUTE)
    next(n for n in r2["nodos"] if n["id"] == "FX-L1-N08")["el_m"] += 0.002
    assert _comparar(perfil.calcular(r2), GOLDEN) != []
