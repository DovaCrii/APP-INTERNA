import io
import math
import re

import numpy as np
import pytest
import trimesh
from jej_kernel import contratos, geo, reglas
from jej_kernel.modelo import generar, glb, malla

from . import helpers as h

VFX = contratos.DIR_FIXTURES / "visor_fx"
GEORREF = h.cargar("georef_fx.json")
PARAMS_GEOM = contratos.cargar_json(VFX / "generador_params_fx.json")
CFG = contratos.cargar_json(VFX / "scene_config_fx_v1.json")
COLORES = {c["k"]: c["color"] for c in CFG["capas"]}
MARCO = geo.marco_desde_georeference(GEORREF)
R_CURVA_MM = 1.5 * 100.0  # codo_r_sobre_od (FIXTURE) * OD


def _gen(route=None, **kw):
    return generar.generar_modelo(route or h.route_v1(), GEORREF, PARAMS_GEOM, COLORES, **kw)


def _v2():
    return h.aplicar_mods(h.route_v1(), h.cargar("linea_fx_v2.mods.json")["mods"])


def test_determinismo_tres_corridas():
    salidas = [_gen() for _ in range(3)]
    for clave in ("glb", "meta_bytes", "manifiesto_bytes", "bom_bytes"):
        assert len({s[clave] for s in salidas}) == 1, clave


def test_elementos_y_manifiesto_valido():
    s = _gen()
    contratos.validar("model-manifest-1", s["manifiesto"])
    ids = {e["jej_id"] for e in s["manifiesto"]["elementos"]}
    esperados = {f"FX-L1-S{i:02d}" for i in range(1, 12)} | {
        "FX-L1-N04.CODO", "FX-L1-N06.CODO", "FX-L1-V1.CUERPO", "FX-L1-V1.ACTUADOR",
        "FX-L1-SP1", "FX-L1-SP2", "FX-L1-TERRENO",
    }  # fmt: skip
    assert ids == esperados and len(s["manifiesto"]["elementos"]) == 18
    nodos = [e["nodo_glb"] for e in s["manifiesto"]["elementos"]]
    assert len(set(nodos)) == len(nodos)
    assert set(s["meta"]) == set(nodos)
    assert all(v["m"] and v["d"].endswith("[FIXTURE]") for v in s["meta"].values())


def test_grupo_de_la_valvula_y_capas():
    s = _gen()
    por_id = {e["jej_id"]: e for e in s["manifiesto"]["elementos"]}
    assert por_id["FX-L1-V1.CUERPO"]["props"]["grupo"] == "FX-L1-V1"
    assert por_id["FX-L1-V1.ACTUADOR"]["props"]["grupo"] == "FX-L1-V1"
    assert por_id["FX-L1-S01"]["props"]["grupo"] is None
    assert {e["capa"] for e in por_id.values()} == set(COLORES)
    assert por_id["FX-L1-S01"]["nodo_glb"] == "TUBO_hdpe_FX-L1-S01"
    assert por_id["FX-L1-V1.CUERPO"]["nodo_glb"] == "VALVULA_cuerpo_FX-L1-V1.CUERPO"
    assert por_id["FX-L1-V1.ACTUADOR"]["nodo_glb"] == "ACTUADOR_FX-L1-V1.ACTUADOR"


def test_ifc_guid_determinista_y_con_formato():
    g = generar.ifc_guid_desde("FX-L1-S01")
    assert re.fullmatch(r"[0-9A-Za-z_$]{22}", g)
    assert g == generar.ifc_guid_desde("FX-L1-S01")
    s = _gen()
    guids = [e["ifc_guid"] for e in s["manifiesto"]["elementos"]]
    assert len(set(guids)) == len(guids)
    assert generar.ifc_guid_desde("FX-L1-S01") != generar.ifc_guid_desde("FX-L1-S02")


def _vertices_absolutos_escena_mm(doc, binario, i):
    """Lector propio e independiente del generador: posiciones absolutas en escena Z-up (mm)."""
    malla_i = doc["meshes"][doc["nodes"][i]["mesh"]]
    acc = doc["accessors"][malla_i["primitives"][0]["attributes"]["POSITION"]]
    vista = doc["bufferViews"][acc["bufferView"]]
    datos = np.frombuffer(
        binario, dtype="<f4", count=acc["count"] * 3, offset=vista["byteOffset"]
    ).reshape(-1, 3)
    t = np.array(doc["nodes"][i]["translation"], dtype=np.float64)
    g = datos.astype(np.float64) + t  # GLB Y-up mm absoluto
    return np.column_stack([g[:, 0], -g[:, 2], g[:, 1]])  # escena Z-up


def _a_proyectado(p):
    return np.array(geo.escena_a_proyectado(tuple(p), MARCO))


def test_glb_abre_con_trimesh_y_extremos_de_eje_a_0_01_mm():
    s = _gen()
    escena = trimesh.load(io.BytesIO(s["glb"]), file_type="glb")
    assert len(escena.geometry) == 18
    assert set(escena.geometry) == {e["nodo_glb"] for e in s["manifiesto"]["elementos"]}

    doc, binario = glb.leer_glb(s["glb"])
    assert len(doc["nodes"]) == 18
    assert all(n["extras"]["jej_id"] for n in doc["nodes"])
    route = h.route_v1()
    nodos = {n["id"]: np.array([n["e_m"], n["n_m"], n["el_m"]]) for n in route["nodos"]}
    orden = [t["id"] for t in route["tramos"]]
    # recortes (mm) por codo: t = R*tan(phi/2), con phi calculado independientemente
    trim = {}
    for _c_id, (a_id, b_id, c2_id, s_in, s_out) in {
        "FX-L1-N04": ("FX-L1-N03", "FX-L1-N04", "FX-L1-N05", "FX-L1-S03", "FX-L1-S04"),
        "FX-L1-N06": ("FX-L1-N05", "FX-L1-N06", "FX-L1-N07", "FX-L1-S05", "FX-L1-S06"),
    }.items():
        d1 = nodos[b_id] - nodos[a_id]
        d2 = nodos[c2_id] - nodos[b_id]
        phi = math.acos(np.dot(d1, d2) / np.linalg.norm(d1) / np.linalg.norm(d2))
        t_mm = R_CURVA_MM * math.tan(phi / 2.0)
        trim[(s_in, "fin")] = trim[(s_out, "ini")] = t_mm
    por_nodo = {n["extras"]["jej_id"]: i for i, n in enumerate(doc["nodes"])}
    for t in route["tramos"]:
        d = nodos[t["hasta"]] - nodos[t["desde"]]
        d = d / np.linalg.norm(d)
        esp0 = nodos[t["desde"]] + d * trim.get((t["id"], "ini"), 0.0) / 1000.0
        esp1 = nodos[t["hasta"]] - d * trim.get((t["id"], "fin"), 0.0) / 1000.0
        v = _vertices_absolutos_escena_mm(doc, binario, por_nodo[t["id"]])
        p0, p1 = _a_proyectado(v[-2]), _a_proyectado(v[-1])
        assert np.abs(p0 - esp0).max() * 1000.0 <= 0.01, (t["id"], p0, esp0)
        assert np.abs(p1 - esp1).max() * 1000.0 <= 0.01, (t["id"], p1, esp1)
    assert orden[0] == "FX-L1-S01"


def test_terreno_en_yup_correcto():
    s = _gen()
    doc, _ = glb.leer_glb(s["glb"])
    n = next(n for n in doc["nodes"] if n["extras"]["jej_id"] == "FX-L1-TERRENO")
    # EL mínima 99,0 con origen 100,0 -> -1000 mm, menos 1 m de desnivel = -2000 mm (Z escena = Y GLB)
    assert n["translation"][1] == pytest.approx(-2000.0, abs=1e-6)
    assert n["extras"]["capa"] == "terreno"


def test_geometria_del_codo():
    c = np.array([0.0, 0.0, 0.0])
    d1, d2 = np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])
    g = malla.geometria_codo(c, d1, d2, 150.0)
    assert g["t"] == pytest.approx(150.0, abs=1e-9)
    assert np.linalg.norm(g["A"] - g["O"]) == pytest.approx(150.0, abs=1e-9)
    assert np.linalg.norm(g["B"] - g["O"]) == pytest.approx(150.0, abs=1e-9)
    assert np.allclose(g["B"], c + d2 * g["t"], atol=1e-9)
    assert np.allclose(g["A"], c - d1 * g["t"], atol=1e-9)
    assert malla.geometria_codo(c, d1, d1, 150.0) is None
    with pytest.raises(ValueError):
        malla.geometria_codo(c, d1, -d1, 150.0)


def test_segmentos_por_tolerancia_de_cuerda():
    n = malla.n_segmentos(50.0, 1.0)
    assert 8 <= n <= 64
    flecha = 50.0 * (1 - math.cos(math.pi / n))
    assert flecha <= 1.0 + 1e-9
    assert malla.n_segmentos(50.0, 100.0) == 8


def test_bom():
    s = _gen()
    b = s["bom"]
    assert (len(b["tubos"]), len(b["codos"]), len(b["valvulas"]), len(b["soportes"])) == (
        11,
        2,
        1,
        2,
    )
    eje = b["resumen"]["largo_eje_total_m"]
    assert eje == pytest.approx(110.004749885943145, abs=1e-5)
    # 4 extremos recortados en ~R*tan(45°) = 150 mm cada uno
    assert eje - b["resumen"]["largo_recto_total_m"] == pytest.approx(0.6, abs=0.01)


def test_qa_en_el_manifiesto():
    assert _gen()["manifiesto"]["qa"]["resultado"] == "NO_EJECUTADO"
    qa = reglas.evaluar(h.route_v1(), h.parametros_fx(), {"proyecto": "FX-PROY", "version": 1})
    assert _gen(qa_informe=qa)["manifiesto"]["qa"]["resultado"] == "OK"
    malo = h.aplicar_mods(
        h.route_v1(),
        [{"op": "set", "coleccion": "nodos", "id": "FX-L1-N08", "campo": "el_m", "valor": 99.52}],
    )
    qa2 = reglas.evaluar(malo, h.parametros_fx(), {"proyecto": "FX-PROY", "version": 1})
    s = _gen(malo, qa_informe=qa2)
    assert s["manifiesto"]["qa"]["resultado"] == "FALLA"
    assert len(s["manifiesto"]["qa"]["informe_sha256"]) == 64


def test_v2_tiene_sp3_y_no_sp1_y_otro_sha():
    s1, s2 = _gen(), _gen(_v2(), version_numero=2)
    ids2 = {e["jej_id"] for e in s2["manifiesto"]["elementos"]}
    assert "FX-L1-SP3" in ids2 and "FX-L1-SP1" not in ids2
    assert s1["manifiesto"]["archivos"]["glb"] != s2["manifiesto"]["archivos"]["glb"]
    assert s2["manifiesto"]["modelo"]["version_numero"] == 2


def test_parametros_geometricos_invalidos_se_rechazan():
    malos = {**PARAMS_GEOM, "parametros": {**PARAMS_GEOM["parametros"]}}
    malos["parametros"]["cuerda_tol_mm"] = {"valor": -1.0, "unidad": "mm", "fuente": "FIXTURE"}
    with pytest.raises(contratos.ContratoInvalido):
        generar.generar_modelo(h.route_v1(), GEORREF, malos, COLORES)


def test_escribir_salidas(tmp_path):
    s = _gen()
    shas = generar.escribir_salidas(s, tmp_path / "v1")
    assert set(shas) == {"modelo.glb", "meta.json", "manifiesto.json", "bom.json"}
    assert (tmp_path / "v1" / "modelo.glb").read_bytes() == s["glb"]
    assert shas["modelo.glb"] == s["manifiesto"]["archivos"]["glb"]
    assert shas["meta.json"] == s["manifiesto"]["archivos"]["meta"]
