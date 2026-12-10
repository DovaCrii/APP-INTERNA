"""T6: grafo desde caso + route-models (longitudes 3D, uniones, SHA, K de componentes y CODO)."""

import copy
import math

import pytest
from jej_hidraulica import catalogo
from jej_hidraulica.base import red as R
from jej_hidraulica.errores import (
    CasoInvalido,
    CasoObsoleto,
    UnionLejana,
)
from jej_kernel import canonico

from .helpers_hid import HFX, aplicar, cargar, rutas_fx

RUTAS = R.leer_rutas(rutas_fx())
NEG = cargar("negativos_hid.json")


def construir(caso_nombre="caso_linea_fx.json", mods=(), rutas=None):
    caso = aplicar(cargar(caso_nombre), list(mods))
    cats = catalogo.cargar_catalogos(HFX, caso["catalogos"])
    return R.construir_red(caso, rutas if rutas is not None else RUTAS, cats)


def test_longitudes_3d_y_delta_z_igualan_el_oraculo_de_la_prueba():
    red = construir("caso_rama_fx.json")
    assert len(red.tubos) == 3 + 2 + 3
    for t in red.tubos:
        r = RUTAS[t.linea]
        nodos = {n["id"]: n for n in r["nodos"]}
        a, b = nodos[t.desde_nodo], nodos[t.hasta_nodo]
        esperado = math.dist((a["e_m"], a["n_m"], a["el_m"]), (b["e_m"], b["n_m"], b["el_m"]))
        assert abs(t.longitud_m - esperado) <= 1e-9
        assert abs(t.delta_z_m - (b["el_m"] - a["el_m"])) <= 1e-12


def test_longitud_de_la_linea_fx_vs_suma_de_segmentos():
    red = construir()
    assert abs(red.tubos[0].longitud_m - math.sqrt(10.0**2 + 0.1**2)) <= 1e-9
    assert len(red.tubos) == 11 and len(red.grupos) == 12


def test_diametros_rugosidad_y_origen_desde_catalogo():
    red = construir()
    assert all(abs(t.d_m - 0.080) <= 1e-15 and t.di_origen == "CATALOGO" for t in red.tubos)
    assert all(abs(t.eps_m - 1.5e-6) <= 1e-18 for t in red.tubos)
    assert red.faltantes == []


def test_k_de_componentes_y_codos_desde_catalogo():
    red = construir()
    k = {t.tramo: t.k_total for t in red.tubos}
    assert k["FX-L1-S03"] == pytest.approx(0.9) and k["FX-L1-S05"] == pytest.approx(0.9)
    assert k["FX-L1-S09"] == pytest.approx(0.2)  # válvula FX-VALV-A
    assert k["FX-L1-S01"] == 0.0
    tr = {t.tramo: t.k_total for t in construir("caso_rama_fx.json").tubos}
    assert tr["FX-TR-S02"] == pytest.approx(0.2 + 0.9)  # válvula + codo N03


def test_uniones_fusionan_nodos_y_forman_una_subred():
    rama = construir("caso_rama_fx.json")
    assert len(rama.grupos) == 11 - 2
    assert rama.indice_nodo[("FX-TR", "FX-TR-N04")] == rama.indice_nodo[("FX-RA", "FX-RA-N01")]
    assert rama.indice_nodo[("FX-TR", "FX-TR-N04")] == rama.indice_nodo[("FX-RB", "FX-RB-N01")]
    assert len(rama.subredes) == 1 and rama.subredes[0].tiene_carga_fija
    malla = construir("caso_malla_fx.json")
    assert len(malla.grupos) == 8 and len(malla.subredes) == 1


def test_carga_fija_y_demandas():
    red = construir("caso_rama_fx.json")
    i = red.indice_nodo[("FX-TR", "FX-TR-N01")]
    assert red.carga_fija_m[i] == pytest.approx(100.0 + 300000.0 / (998.0 * 9.81), rel=1e-14)
    assert sorted(d for d in red.demanda_m3_s if d) == [0.003, 0.004]


def test_es_fixture_se_propaga():
    assert construir().es_fixture is True


def test_negativo_route_sha_distinto():
    n = NEG["ROUTE_SHA_DISTINTO"]
    with pytest.raises(CasoObsoleto) as e:
        construir(n["base"], n["mods"])
    assert e.value.lineas[0][0] == "FX-L1" and e.value.lineas[0][1] == "0" * 64


def test_la_ruta_cambiada_deja_el_caso_obsoleto():
    rutas = copy.deepcopy(RUTAS)
    rutas["FX-L1"]["nodos"][3]["el_m"] += 0.001
    with pytest.raises(CasoObsoleto) as e:
        construir(rutas=rutas)
    assert e.value.lineas[0][2] == canonico.sha256_route(rutas["FX-L1"])


def test_negativo_union_lejana():
    n = NEG["UNION_LEJANA"]
    with pytest.raises(UnionLejana) as e:
        construir(n["base"], n["mods"])
    assert e.value.distancia_m == pytest.approx(1.5, abs=1e-12) and e.value.tolerancia_m == 1.0


def test_union_justo_en_la_tolerancia_pasa():
    construir("caso_malla_fx.json", [{"set": "parametros/tolerancia_union/valor", "valor": 1.5}])


def test_negativo_nodo_aislado_da_no_evaluado_en_su_subred():
    n = NEG["NODO_AISLADO"]
    red = construir(n["base"], n["mods"])
    sin = [s for s in red.subredes if not s.tiene_carga_fija]
    assert len(sin) == 1 and sorted(sin[0].lineas) == n["esperado"]["lineas"]
    motivos = red.motivos_de(sin[0])
    assert [m.codigo for m in motivos] == [n["esperado"]["no_evaluado"]]
    con = [s for s in red.subredes if s.tiene_carga_fija][0]
    assert red.motivos_de(con) == []


def test_codo_sin_k_da_no_evaluado_en_las_perdidas():
    for mod in (
        {"set": "lineas/0/codo_catalog_item", "valor": "FX-CODO-SIN-K"},
        {"remove": "lineas/0/codo_catalog_item"},
        {"set": "lineas/0/codo_catalog_item", "valor": "NO-EXISTE"},
    ):
        red = construir(mods=[mod])
        cods = [f for f in red.faltantes if f.motivo.codigo == "CODO_SIN_K"]
        assert len(cods) == 1 and cods[0].lineas == ("FX-L1",)
        assert [m.codigo for m in red.motivos_de(red.subredes[0])] == ["CODO_SIN_K"]


def test_parametro_ausente_es_faltante_global():
    red = construir(mods=[{"remove": "parametros/tolerancia_caudal"}])
    assert [f.motivo.codigo for f in red.faltantes] == ["PARAMETRO_NO_DECLARADO"]
    assert red.faltantes[0].lineas == ()
    red = construir(mods=[{"remove": "parametros/re_laminar_max"}])
    assert [f.motivo.codigo for f in red.faltantes] == ["LIMITES_REGIMEN_NO_DECLARADOS"]


def test_tuberia_fuera_de_catalogo_y_diametro_por_sdr():
    rutas = copy.deepcopy(RUTAS)
    for t in rutas["FX-L1"]["tramos"]:
        t["spec_ref"] = "FX-SPEC-SDR@1"
    caso = cargar("caso_linea_fx.json")
    caso["lineas"][0]["route_sha256"] = canonico.sha256_route(rutas["FX-L1"])
    cats = catalogo.cargar_catalogos(HFX, caso["catalogos"])
    red = R.construir_red(caso, rutas, cats)
    assert red.tubos[0].d_m == pytest.approx(0.080) and red.tubos[0].di_origen.startswith("SDR:")
    rutas["FX-L1"]["tramos"][0]["od_mm"] = 123.0
    caso["lineas"][0]["route_sha256"] = canonico.sha256_route(rutas["FX-L1"])
    red = R.construir_red(caso, rutas, cats)
    assert [f.motivo.codigo for f in red.faltantes] == ["TUBERIA_NO_EN_CATALOGO"]


def test_material_distinto_al_de_la_spec_es_invalido():
    rutas = copy.deepcopy(RUTAS)
    rutas["FX-L1"]["tramos"][0]["material"] = "OTRO-MAT"
    caso = cargar("caso_linea_fx.json")
    caso["lineas"][0]["route_sha256"] = canonico.sha256_route(rutas["FX-L1"])
    with pytest.raises(CasoInvalido):
        R.construir_red(caso, rutas, catalogo.cargar_catalogos(HFX, caso["catalogos"]))


def test_referencias_rotas_son_invalidas():
    with pytest.raises(CasoInvalido):  # línea sin route-model
        construir(rutas={})
    with pytest.raises(CasoInvalido):  # unión a nodo inexistente
        construir(
            "caso_rama_fx.json",
            [{"set": "uniones/0/a/nodo", "valor": "FX-TR-N99"}],
        )
    with pytest.raises(CasoInvalido):  # dos cargas fijas en el mismo nodo
        construir(
            mods=[
                {
                    "set": "condiciones/1",
                    "valor": {
                        "nodo": {"linea": "FX-L1", "nodo": "FX-L1-N01"},
                        "tipo": "CARGA_FIJA",
                        "presion_manometrica": cargar("caso_linea_fx.json")["condiciones"][0][
                            "presion_manometrica"
                        ],
                    },
                }
            ]
        )


def test_leer_rutas_rechaza_linea_duplicada(tmp_path):
    import shutil

    for i in range(2):
        shutil.copy(HFX / "troncal_fx.route.json", tmp_path / f"t{i}.route.json")
    with pytest.raises(CasoInvalido):
        R.leer_rutas([tmp_path])


def test_friccion_transicion_ausente_es_faltante_global_con_su_motivo():
    red = construir(mods=[{"remove": "parametros/friccion_transicion"}])
    assert red.parametros.friccion_transicion is None
    assert [f.motivo.codigo for f in red.faltantes] == ["METODO_TRANSICION_NO_DECLARADO"]
    assert red.faltantes[0].lineas == ()
    assert construir().parametros.friccion_transicion == "HERMITE_CUBICA_RE"


def test_friccion_transicion_con_procedencia_incoherente_con_es_fixture():
    from jej_hidraulica.errores import ProcedenciaIncoherente

    with pytest.raises(ProcedenciaIncoherente):
        construir(
            mods=[
                {"set": "parametros/friccion_transicion/procedencia", "valor": "INFORMADO_PERSONA"}
            ]
        )
