"""T8: resultado y CLI de punta a punta con oráculos independientes."""

import json
import math
import os
import shutil
import subprocess
import sys

import fluids.friction as ff
import numpy as np
import pytest
from jej_hidraulica import __main__ as cli
from jej_hidraulica import catalogo
from jej_hidraulica.base import friccion as F
from jej_hidraulica.base import red as R
from jej_kernel import canonico, contratos

from .helpers_hid import HFX, LFX, aplicar, cargar, rutas_fx
from .oraculo_hardy_cross import hardy_cross, suma_por_lazo

RAIZ_SERVER = HFX.parents[2] / "server"
RHO, MU, G = 998.0, 1.0e-3, 9.81  # FIXTURE (los mismos de fluido_agua_fx y parametros del caso)


def correr(tmp_path, caso, nombre="res.json", rutas=None):
    """Escribe el caso (con copias de los catálogos) y ejecuta la CLI; devuelve (código, resultado)."""
    for n in ("fluido_agua_fx.json", "material_fx.json", "componentes_fx.json"):
        shutil.copy(HFX / n, tmp_path / n)
    ruta_caso = tmp_path / "caso.json"
    ruta_caso.write_text(json.dumps(caso), encoding="utf-8")
    salida = tmp_path / nombre
    cod = cli.main(
        [
            "calcular",
            "--caso",
            str(ruta_caso),
            "--rutas",
            *map(str, rutas or rutas_fx()),
            "--salida",
            str(salida),
        ]
    )
    return cod, (json.loads(salida.read_text(encoding="utf-8")) if salida.exists() else None)


def por_id(filas, clave="id"):
    return {f[clave]: f for f in filas}


def test_linea_individual_vs_oraculo_analitico(tmp_path):
    cod, res = correr(tmp_path, cargar("caso_linea_fx.json"))
    assert cod == 0 and res["estado"] == "CALCULADO" and res["es_fixture"] is True
    route = contratos.cargar_json(LFX / "linea_fx_v1.route.json")
    q, di, eps = 0.004, 0.080, 1.5e-6
    nodos = {n["id"]: n for n in route["nodos"]}
    suma, ltot = 0.0, 0.0
    ks = {"FX-L1-S03": 0.9, "FX-L1-S05": 0.9, "FX-L1-S09": 0.2}  # codos y válvula (catálogo FX)
    v = q / (math.pi * di**2 / 4.0)
    re = RHO * v * di / MU
    f = ff.Colebrook(re, eps / di)
    for t in route["tramos"]:
        a, b = nodos[t["desde"]], nodos[t["hasta"]]
        L = math.dist((a["e_m"], a["n_m"], a["el_m"]), (b["e_m"], b["n_m"], b["el_m"]))
        ltot += L
        suma += (f * L / di + ks.get(t["id"], 0.0)) * v * v / (2.0 * G)
    n1, n12 = por_id(res["nodos"])["FX-L1-N01"], por_id(res["nodos"])["FX-L1-N12"]
    assert abs((n1["carga_m"] - n12["carga_m"]) - suma) / suma <= 1e-9
    p12 = RHO * G * ((n1["carga_m"] - suma) - 99.0)
    assert abs(n12["presion_pa"] - p12) / p12 <= 1e-9
    assert abs(sum(t["longitud_m"] for t in res["tramos"]) - ltot) <= 1e-9
    assert res["lineas"] == [{"id": "FX-L1", "route_sha256": canonico.sha256_route(route)}]
    assert res["que_no_demuestra"] and any("C-15" in s for s in res["que_no_demuestra"])
    assert res["calibracion"] == "SIN_CALIBRAR" and res["motor"].startswith(
        "jej_hidraulica.motor_1d@"
    )


def test_rama_continuidad_por_nodo_y_ramales(tmp_path):
    cod, res = correr(tmp_path, cargar("caso_rama_fx.json"))
    assert cod == 0
    q = {(t["linea"], t["id"]): t["caudal_m3_s"] for t in res["tramos"]}
    assert q[("FX-TR", "FX-TR-S03")] == pytest.approx(0.007, abs=1e-12)
    assert q[("FX-RA", "FX-RA-S02")] == pytest.approx(0.004, abs=1e-12)
    assert q[("FX-RB", "FX-RB-S03")] == pytest.approx(0.003, abs=1e-12)
    # la carga cae a lo largo de cada ramal
    h = {(n["linea"], n["id"]): n["carga_m"] for n in res["nodos"]}
    assert h[("FX-TR", "FX-TR-N01")] > h[("FX-TR", "FX-TR-N04")] > h[("FX-RA", "FX-RA-N03")]
    assert h[("FX-TR", "FX-TR-N04")] == h[("FX-RA", "FX-RA-N01")] == h[("FX-RB", "FX-RB-N01")]
    assert res["balance"]["residuo_continuidad_max_m3_s"] <= 1e-12


def test_malla_vs_hardy_cross_con_los_tubos_de_la_red(tmp_path):
    caso = cargar("caso_malla_fx.json")
    cod, res = correr(tmp_path, caso)
    assert cod == 0
    cats = catalogo.cargar_catalogos(HFX, caso["catalogos"])
    red = R.construir_red(caso, R.leer_rutas(rutas_fx()), cats)
    L, D, eps, K = (
        np.array([getattr(t, a) for t in red.tubos])
        for a in ("longitud_m", "d_m", "eps_m", "k_total")
    )

    def h_fn(q):
        return F.perdida_tuberia(
            q, L, D, eps, K, rho=RHO, mu=MU, g=G, re_lam_max=2000.0, re_turb_min=4000.0,
            tol_colebrook=1e-14, max_iter_colebrook=100, metodo_transicion="HERMITE_CUBICA_RE",
        ).h_m  # fmt: skip

    desde, hasta = [t.desde for t in red.tubos], [t.hasta for t in red.tubos]
    raiz = red.indice_nodo[("FX-TR", "FX-TR-N01")]
    q_hc, lazos, _ = hardy_cross(desde, hasta, len(red.grupos), h_fn, red.demanda_m3_s, raiz, 1e-15)
    assert len(lazos) == 1
    q_mot = np.array([t["caudal_m3_s"] for t in res["tramos"]])
    assert np.max(np.abs(q_mot - q_hc)) <= 1e-9
    assert max(abs(s) for s in suma_por_lazo(q_mot, lazos, h_fn)) <= 1e-9
    # el reparto es asimétrico: el ramal más corto (RA) lleva más caudal
    assert res["tramos"][3]["caudal_m3_s"] > res["tramos"][5]["caudal_m3_s"]


def test_dos_corridas_dan_el_mismo_sha_y_los_mismos_bytes(tmp_path):
    caso = cargar("caso_rama_fx.json")
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    _, r1 = correr(tmp_path / "a", caso)
    _, r2 = correr(tmp_path / "b", caso)
    assert r1["resultado_sha256"] == r2["resultado_sha256"]
    assert (tmp_path / "a" / "res.json").read_bytes() == (tmp_path / "b" / "res.json").read_bytes()
    # el SHA depende del contenido
    caso2 = aplicar(caso, [{"set": "condiciones/1/caudal/valor", "valor": 0.0041}])
    (tmp_path / "c").mkdir()
    _, r3 = correr(tmp_path / "c", caso2)
    assert (
        r3["resultado_sha256"] != r1["resultado_sha256"] and r3["caso_sha256"] != r1["caso_sha256"]
    )


def test_cli_funciona_sin_django_en_un_proceso_aparte(tmp_path):
    for n in ("fluido_agua_fx.json", "material_fx.json", "componentes_fx.json"):
        shutil.copy(HFX / n, tmp_path / n)
    shutil.copy(HFX / "caso_linea_fx.json", tmp_path / "caso.json")
    codigo = (
        "import sys; from jej_hidraulica.__main__ import main; "
        "c = main(['calcular','--caso',sys.argv[1],'--rutas',sys.argv[2],'--salida',sys.argv[3]]); "
        "assert not [m for m in sys.modules if m == 'django' or m.startswith('django.')]; sys.exit(c)"
    )
    env = {k: v for k, v in os.environ.items() if k != "DJANGO_SETTINGS_MODULE"}
    env["PYTHONPATH"] = str(RAIZ_SERVER)
    p = subprocess.run(
        [sys.executable, "-c", codigo, str(tmp_path / "caso.json"), str(LFX / "linea_fx_v1.route.json"), str(tmp_path / "o.json")],
        capture_output=True, text=True, env=env, cwd=tmp_path,
    )  # fmt: skip
    assert p.returncode == 0, p.stderr
    assert json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))["estado"] == "CALCULADO"


def test_route_sha_distinto_da_resultado_obsoleto(tmp_path):
    n = cargar("negativos_hid.json")["ROUTE_SHA_DISTINTO"]
    cod, res = correr(tmp_path, aplicar(cargar(n["base"]), n["mods"]))
    assert cod == 3 and res["estado"] == "OBSOLETO"
    assert res["lineas"][0]["route_sha256"] == "0" * 64
    assert res["lineas"][0]["route_sha256_actual"] == canonico.sha256_route(
        contratos.cargar_json(LFX / "linea_fx_v1.route.json")
    )
    assert (
        res["tramos"] == []
        and res["no_evaluado"][0]["codigo"] == "CASO_OBSOLETO"
        and res["que_no_demuestra"]
    )


def test_union_lejana_es_error_de_entrada_sin_resultado(tmp_path):
    n = cargar("negativos_hid.json")["UNION_LEJANA"]
    cod, res = correr(tmp_path, aplicar(cargar(n["base"]), n["mods"]))
    assert cod == 2 and res is None


def test_nodo_aislado_deja_su_subred_no_evaluada_y_calcula_el_resto(tmp_path):
    n = cargar("negativos_hid.json")["NODO_AISLADO"]
    cod, res = correr(tmp_path, aplicar(cargar(n["base"]), n["mods"]))
    assert cod == 1 and res["estado"] == "NO_EVALUADO"
    est = {t["id"]: (t["estado"], t["caudal_m3_s"]) for t in res["tramos"]}
    assert est["FX-TR-S01"][0] == "CALCULADO" and est["FX-RA-S01"][0] == "CALCULADO"
    assert est["FX-RB-S01"] == ("NO_EVALUADO", None)
    assert [m["codigo"] for m in res["no_evaluado"]] == ["NODO_SIN_CARGA_FIJA"]
    assert all(t["regimen"] == "NO_EVALUADO" for t in res["tramos"] if t["linea"] == "FX-RB")


def test_codo_sin_k_deja_las_perdidas_no_evaluadas(tmp_path):
    caso = aplicar(
        cargar("caso_linea_fx.json"),
        [{"set": "lineas/0/codo_catalog_item", "valor": "FX-CODO-SIN-K"}],
    )
    cod, res = correr(tmp_path, caso)
    assert cod == 1 and res["estado"] == "NO_EVALUADO"
    assert [m["codigo"] for m in res["no_evaluado"]] == ["CODO_SIN_K"]
    assert all(t["caudal_m3_s"] is None and t["perdida_friccion_m"] is None for t in res["tramos"])
    assert all(n["presion_pa"] is None for n in res["nodos"])


def test_limites_de_regimen_no_declarados_dan_no_evaluado(tmp_path):
    caso = aplicar(cargar("caso_linea_fx.json"), [{"remove": "parametros/re_turbulento_min"}])
    cod, res = correr(tmp_path, caso)
    assert cod == 1 and res["estado"] == "NO_EVALUADO"
    assert res["no_evaluado"][0]["codigo"] == "LIMITES_REGIMEN_NO_DECLARADOS"


def test_maximo_de_iteraciones_uno_da_no_convergido(tmp_path):
    caso = aplicar(
        cargar("caso_rama_fx.json"), [{"set": "parametros/max_iteraciones/valor", "valor": 1}]
    )
    cod, res = correr(tmp_path, caso)
    assert cod == 1 and res["estado"] == "NO_CONVERGIDO"
    assert res["balance"]["iteraciones_adim"] == 1
    assert all(t["estado"] == "NO_CONVERGIDO" and t["caudal_m3_s"] is None for t in res["tramos"])


def test_transicion_de_regimen_es_advertencia_explicita(tmp_path):
    q = 3000.0 * MU * math.pi * 0.08 / (4.0 * RHO)  # Re ~ 3000 en di = 80 mm
    caso = aplicar(
        cargar("caso_linea_fx.json"), [{"set": "condiciones/1/caudal/valor", "valor": q}]
    )
    cod, res = correr(tmp_path, caso)
    assert cod == 0 and res["estado"] == "CALCULADO"
    assert {t["regimen"] for t in res["tramos"]} == {"TRANSICION"}
    adv = [a for a in res["advertencias"] if a["codigo"] == "REGIMEN_TRANSICION"]
    assert len(adv) == 11 and "Colebrook" in adv[0]["mensaje"]


def test_diametro_por_sdr_se_advierte_y_no_se_usa_para_acero(tmp_path):
    rutas = {}
    for p in rutas_fx():
        r = contratos.cargar_json(p)
        rutas[r["linea"]["id"]] = r
    r = rutas["FX-L1"]
    for t in r["tramos"]:
        t["spec_ref"] = "FX-SPEC-SDR@1"
    caso = cargar("caso_linea_fx.json")
    caso["lineas"][0]["route_sha256"] = canonico.sha256_route(r)
    ruta_mod = tmp_path / "L1.route.json"
    ruta_mod.write_text(json.dumps(r), encoding="utf-8")
    cod, res = correr(tmp_path, caso, rutas=[ruta_mod])
    assert cod == 0 and {a["codigo"] for a in res["advertencias"]} == {"DIAMETRO_POR_SDR"}
    assert res["tramos"][0]["diametro_interno_mm"] == pytest.approx(80.0)


def test_errores_de_entrada_dan_codigo_2(tmp_path):
    assert (
        cli.main(
            [
                "calcular",
                "--caso",
                str(tmp_path / "no.json"),
                "--rutas",
                str(tmp_path),
                "--salida",
                str(tmp_path / "o.json"),
            ]
        )
        == 2
    )
    caso = aplicar(
        cargar("caso_linea_fx.json"), [{"set": "parametros/gravedad/fuente", "valor": ""}]
    )
    cod, res = correr(tmp_path, caso)
    assert cod == 2 and res is None


@pytest.mark.parametrize("caso", ["caso_linea_fx.json", "caso_rama_fx.json", "caso_malla_fx.json"])
def test_fixtures_con_friccion_transicion_siguen_calculados(tmp_path, caso):
    cod, res = correr(tmp_path, cargar(caso))
    assert cod == 0 and res["estado"] == "CALCULADO" and res["no_evaluado"] == []


def test_sin_friccion_transicion_el_caso_es_no_evaluado_con_motivo(tmp_path):
    caso = aplicar(cargar("caso_malla_fx.json"), [{"remove": "parametros/friccion_transicion"}])
    cod, res = correr(tmp_path, caso)
    assert cod == 1 and res["estado"] == "NO_EVALUADO"
    assert [m["codigo"] for m in res["no_evaluado"]] == ["METODO_TRANSICION_NO_DECLARADO"]
    assert all(t["estado"] == "NO_EVALUADO" and t["caudal_m3_s"] is None for t in res["tramos"])


def test_el_metodo_declarado_cambia_el_resultado_y_la_advertencia(tmp_path):
    """Control: con Re en la banda, los dos métodos dan resultados distintos y declaran su método."""
    base = cargar("caso_rama_fx.json")
    # demanda baja: Re en la banda en algún tubo (D = 80 mm: Re 3000 <-> q ~ 1,9e-4 m3/s)
    caso_h = aplicar(base, [{"set": "condiciones/1/caudal/valor", "valor": 2.0e-4}])
    caso_c = aplicar(
        caso_h,
        [{"set": "parametros/friccion_transicion/metodo", "valor": "COLEBROOK_SIN_INTERPOLAR"}],
    )
    (tmp_path / "h").mkdir()
    (tmp_path / "c").mkdir()
    ch, rh = correr(tmp_path / "h", caso_h)
    cc, rc = correr(tmp_path / "c", caso_c)
    assert ch == 0 and cc == 0
    ah = [m for m in rh["advertencias"] if m["codigo"] == "REGIMEN_TRANSICION"]
    ac = [m for m in rc["advertencias"] if m["codigo"] == "REGIMEN_TRANSICION"]
    assert ah and ac
    assert all("HERMITE_CUBICA_RE" in m["mensaje"] for m in ah)
    assert all("COLEBROOK_SIN_INTERPOLAR" in m["mensaje"] for m in ac)
    assert rh["resultado_sha256"] != rc["resultado_sha256"]


def test_no_convergido_cerca_del_limite_de_regimen_cuenta_los_tubos(tmp_path):
    """Diagnóstico H1b: con demanda baja el último iterado deja tubos con Re cerca de la banda."""
    caso = aplicar(
        cargar("caso_rama_fx.json"),
        [
            {"set": "parametros/max_iteraciones/valor", "valor": 1},
            {"set": "condiciones/1/caudal/valor", "valor": 2.0e-4},
            {"set": "parametros/friccion_transicion/metodo", "valor": "COLEBROOK_SIN_INTERPOLAR"},
        ],
    )
    cod, res = correr(tmp_path, caso)
    assert cod == 1 and res["estado"] == "NO_CONVERGIDO"
    d = [m for m in res["advertencias"] if m["codigo"] == "NO_CONVERGIDO_CERCA_LIMITE_REGIMEN"]
    assert d and "tubos tienen Re a menos de un ancho de banda" in d[0]["mensaje"]
    assert "COLEBROOK_SIN_INTERPOLAR" in d[0]["mensaje"]
    n = int(d[0]["mensaje"].split(" de ")[0])
    assert 1 <= n <= len(res["tramos"])


def test_no_convergido_lejos_de_los_limites_no_emite_el_diagnostico(tmp_path):
    caso = aplicar(
        cargar("caso_rama_fx.json"), [{"set": "parametros/max_iteraciones/valor", "valor": 1}]
    )
    cod, res = correr(tmp_path, caso)
    assert cod == 1 and res["estado"] == "NO_CONVERGIDO"
    assert not [m for m in res["advertencias"] if m["codigo"].startswith("NO_CONVERGIDO_CERCA")]
