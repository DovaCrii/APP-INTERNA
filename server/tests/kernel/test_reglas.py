import pytest
from jej_kernel import reglas, ruta

from . import helpers as h

ESP = h.cargar("qa_esperado_v1.json")
NEG = h.cargar("negativos.json")
PARAMS = h.parametros_fx()
REF = {"proyecto": "FX-PROY", "version": 1}
TOL = ESP["tolerancia_valor"]


def _por_regla(informe):
    out: dict[str, dict] = {}
    for r in informe["resultados"]:
        out.setdefault(r["regla"], {})[r["elemento_id"]] = r
    return out


def test_estaciones_fixture():
    r = h.route_v1()
    est = ruta.estaciones(r)
    assert est["nodos"]["FX-L1-N04"] == pytest.approx(30.001499962501875, abs=1e-9)
    assert est["nodos"]["FX-L1-N05"] == pytest.approx(40.001624961720635, abs=1e-9)
    assert est["nodos"]["FX-L1-N08"] == pytest.approx(70.002749935940645, abs=1e-9)
    assert ruta.estacion_total_m(est) == pytest.approx(110.004749885943145, abs=1e-9)


def test_caso_positivo_v1():
    inf = reglas.evaluar(h.route_v1(), PARAMS, REF)
    por = _por_regla(inf)
    for tid, (ver, val) in ESP["R-PEND"].items():
        assert por["R-PEND"][tid]["veredicto"] == ver
        assert por["R-PEND"][tid]["valor"] == pytest.approx(val, abs=TOL["pct"])
    for eid, (ver, val) in ESP["R-COTA"].items():
        assert por["R-COTA"][eid]["veredicto"] == ver
        assert por["R-COTA"][eid]["valor"] == pytest.approx(val, abs=TOL["mm"])
    for eid, (ver, val) in ESP["R-VANO"].items():
        assert por["R-VANO"][eid]["veredicto"] == ver
        assert por["R-VANO"][eid]["valor"] == pytest.approx(val, abs=TOL["m"])
    assert len(por["R-CONT"]) == ESP["R-CONT"]["n_resultados"]
    assert all(r["veredicto"] == "OK" for r in por["R-CONT"].values())
    assert inf["resumen"] == ESP["resumen"]
    assert inf["publicable"] is True


def test_informe_valida_contra_esquema():
    from jej_kernel import contratos

    inf = reglas.evaluar(h.route_v1(), PARAMS, REF)
    cs = {
        "schema": "jej.changeset/1",
        "id": "FX-CS-1",
        "linea_id": "FX-L1",
        "base_version": None,
        "tipo": "EDITADO",
        "estado": "BORRADOR",
        "autor": "fixture",
        "operaciones": [{"op": "FIJAR_EL_NODO", "nodo_id": "FX-L1-N02", "el_m": 99.9}],
        "route_sha256_resultante": None,
        "qa_informe": inf,
        "vinculos": [],
        "version": 1,
        "relojes": h.route_v1()["relojes"],
    }
    contratos.validar("changeset-1", cs)


def test_resultados_ordenados():
    inf = reglas.evaluar(h.route_v1(), PARAMS, REF)
    claves = [(r["regla"], r["elemento_id"]) for r in inf["resultados"]]
    assert claves == sorted(claves)


@pytest.mark.parametrize("nombre", list(NEG))
def test_controles_negativos(nombre):
    caso = NEG[nombre]
    r = h.aplicar_mods(h.route_v1(), caso["mods"])
    inf = reglas.evaluar(r, PARAMS, REF)
    por = _por_regla(inf)
    for regla, esperados in caso["esperado"].items():
        if regla.startswith("resto_"):
            base = regla.removeprefix("resto_")
            nombrados = set(caso["esperado"][base])
            for eid, res in por[base].items():
                if eid not in nombrados:
                    assert res["veredicto"] == "OK", (eid, res)
            continue
        for eid, tupla in esperados.items():
            res = por[regla][eid]
            assert res["veredicto"] == tupla[0], (eid, res)
            if regla == "R-CONT":
                assert res["codigo"] == tupla[1]
                continue
            assert res["valor"] == pytest.approx(tupla[1], abs=1e-6)
            lim = tupla[2] if len(tupla) > 2 else None
            if lim is None:
                assert res["limite"] is None
            else:
                assert res["limite"] == pytest.approx(lim, abs=1e-9)
    assert inf["publicable"] is (
        not any(
            t[0] == "FALLA"
            for reg, d in caso["esperado"].items()
            if not reg.startswith("resto_")
            for t in d.values()
        )
    )


def test_parametros_inconsistentes():
    p = {**PARAMS}
    p["pend_min_pct"] = {**p["pend_min_pct"], "valor": 0.0}
    with pytest.raises(reglas.ParametrosInconsistentes):
        reglas.evaluar(h.route_v1(), p, REF)


def test_cont_id_duplicado_y_referencia_inexistente():
    r = h.route_v1()
    r["soportes"][1]["id"] = "FX-L1-SP1"
    inf = reglas.evaluar(r, PARAMS, REF)
    cont = _por_regla(inf)["R-CONT"]
    assert cont["FX-L1-SP1"]["codigo"] == "ID_DUPLICADO"
    r = h.route_v1()
    r["soportes"][0]["tramo"] = "NO-EXISTE"
    cont = _por_regla(reglas.evaluar(r, PARAMS, REF))["R-CONT"]
    assert cont["FX-L1-SP1"]["codigo"] == "REFERENCIA_INEXISTENTE"


def test_cont_cadena_rota_y_nodo_huerfano():
    r = h.route_v1()
    r["tramos"] = [t for t in r["tramos"] if t["id"] != "FX-L1-S06"]
    inf = reglas.evaluar(r, PARAMS, REF)
    por = _por_regla(inf)
    assert por["R-CONT"]["FX-L1-S07"]["codigo"] == "CADENA_ROTA"
    assert por["R-VANO"]["VANO:*"]["veredicto"] == "NO_EVALUADO"
    r = h.route_v1()
    r["nodos"].append({"id": "FX-L1-N99", "tipo": "LIBRE", "e_m": 1.0, "n_m": 1.0, "el_m": 1.0})
    assert (
        _por_regla(reglas.evaluar(r, PARAMS, REF))["R-CONT"]["FX-L1-N99"]["codigo"]
        == "NODO_HUERFANO"
    )


def test_cont_largo_cero_y_componente_fuera_de_tramo_y_dn():
    r = h.route_v1()
    r["nodos"][2]["e_m"] = r["nodos"][1]["e_m"]
    r["nodos"][2]["el_m"] = r["nodos"][1]["el_m"]
    cont = _por_regla(reglas.evaluar(r, PARAMS, REF))["R-CONT"]
    assert cont["FX-L1-S02"]["codigo"] == "TRAMO_LARGO_CERO"
    r = h.route_v1()
    r["componentes"][0]["offset_m"] = 50.0
    cont = _por_regla(reglas.evaluar(r, PARAMS, REF))["R-CONT"]
    assert cont["FX-L1-V1"]["codigo"] == "COMPONENTE_FUERA_DE_TRAMO"
    r = h.route_v1()
    r["componentes"][0]["od_mm"] = 80.0
    cont = _por_regla(reglas.evaluar(r, PARAMS, REF))["R-CONT"]
    assert cont["FX-L1-V1"]["codigo"] == "DN_COMPONENTE_DISTINTO"


def _cont(route):
    return _por_regla(reglas.evaluar(route, PARAMS, REF))["R-CONT"]


def test_sin_tie_out_no_es_publicable_jej_reglas_2():
    # Defecto detectado por Opus: con N12 LIBRE la QA devolvía falla 0 y publicable True.
    r = h.aplicar_mods(
        h.route_v1(),
        [{"op": "set", "coleccion": "nodos", "id": "FX-L1-N12", "campo": "tipo", "valor": "LIBRE"}],
    )
    inf = reglas.evaluar(r, PARAMS, REF)
    assert inf["reglas_version"] == "jej.reglas/2"
    por = _por_regla(inf)
    assert por["R-CONT"]["FX-L1-N01"] == {
        **por["R-CONT"]["FX-L1-N01"],
        "veredicto": "FALLA",
        "codigo": "CADENA_ROTA",
    }
    assert por["R-VANO"]["VANO:*"]["veredicto"] == "NO_EVALUADO"
    assert inf["publicable"] is False


def test_dos_tie_out_marca_todos_los_tie():
    r = h.aplicar_mods(
        h.route_v1(),
        [
            {
                "op": "set",
                "coleccion": "nodos",
                "id": "FX-L1-N06",
                "campo": "tipo",
                "valor": "TIE_OUT",
            }
        ],
    )
    cont = _cont(r)
    malos = {k for k, v in cont.items() if v["veredicto"] == "FALLA"}
    assert malos == {"FX-L1-N01", "FX-L1-N06", "FX-L1-N12"}
    assert all(cont[k]["codigo"] == "CADENA_ROTA" for k in malos)
    assert reglas.evaluar(r, PARAMS, REF)["publicable"] is False


def test_cadena_cortada_marca_solo_tramos_fuera_y_ultimo_nodo():
    r = h.aplicar_mods(h.route_v1(), [{"op": "remove", "coleccion": "tramos", "id": "FX-L1-S06"}])
    cont = _cont(r)
    malos = {k for k, v in cont.items() if v["veredicto"] == "FALLA"}
    assert malos == {"FX-L1-S07", "FX-L1-S08", "FX-L1-S09", "FX-L1-S10", "FX-L1-S11", "FX-L1-N06"}
    assert reglas.evaluar(r, PARAMS, REF)["publicable"] is False


def test_informe_incluye_sha_del_modelo_evaluado():
    from jej_kernel import canonico

    r = h.route_v1()
    assert reglas.evaluar(r, PARAMS, REF)["route_sha256"] == canonico.sha256_route(r)


def test_tramo_vertical_no_evaluado_bloquea_publicar():
    r = h.route_v1()
    r["nodos"][1]["e_m"], r["nodos"][1]["n_m"] = r["nodos"][0]["e_m"], r["nodos"][0]["n_m"]
    inf = reglas.evaluar(r, PARAMS, REF)
    assert any(x["codigo"] == "TRAMO_VERTICAL" for x in inf["resultados"])
    assert inf["publicable"] is False


def test_reduccion_explicita_evita_dn_sin_reduccion():
    r = h.aplicar_mods(h.route_v1(), NEG["CONT-NEG"]["mods"])
    r["componentes"].append(
        {
            "id": "FX-L1-R1",
            "tipo": "REDUCCION",
            "tramo": "FX-L1-S06",
            "offset_m": 0.0,
            "catalog_item": "FX-RED",
            "od_mm": 90.0,
            "tag": "FX-R1",
        }
    )
    r["componentes"].append(
        {
            "id": "FX-L1-R2",
            "tipo": "REDUCCION",
            "tramo": "FX-L1-S07",
            "offset_m": 0.0,
            "catalog_item": "FX-RED",
            "od_mm": 100.0,
            "tag": "FX-R2",
        }
    )
    cont = _por_regla(reglas.evaluar(r, PARAMS, REF))["R-CONT"]
    assert cont["FX-L1-N06"]["veredicto"] == "OK"
    assert cont["FX-L1-N07"]["veredicto"] == "OK"
    # DN_COMPONENTE_DISTINTO: R1 tiene od 90 sobre tramo 90 -> OK; R2 100 sobre tramo 100 -> OK
    assert cont["FX-L1-R1"]["veredicto"] == "OK"
