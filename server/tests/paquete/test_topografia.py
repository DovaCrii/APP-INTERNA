"""Paquete con derivados de Topografía y QA de control (T11, ADR 0034): roles aditivos, coherencia y negativos."""

import json
import shutil
from pathlib import Path

import pytest
from jej_kernel import contratos
from jej_paquete import __main__ as cli
from jej_paquete import armar

ROLES_NUEVOS = {"DERIVADO_TOPO", "QA_CONTROL", "MDT_COG", "CURVAS_GEOJSON"}


@pytest.fixture(scope="module")
def paquete(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("paqt") / "p"
    return carpeta, armar.armar_fx(carpeta, topografia=True)


@pytest.fixture(scope="module")
def paquete_con_marcos(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("paqtm") / "p"
    return carpeta, armar.armar_fx(carpeta, topografia=True, marcos=True)


def _copia(paquete, tmp_path):
    destino = tmp_path / "copia"
    shutil.copytree(paquete[0], destino)
    return destino


def _reescribir_indice(carpeta):
    p = contratos.cargar_json(carpeta / "paquete.json")
    for a in p["archivos"]:
        datos = (carpeta / a["ruta"]).read_bytes()
        a["sha256"], a["tamano_bytes"] = armar.sha_bytes(datos), len(datos)
    p["indice_sha256"] = armar.indice_sha256(p["archivos"])
    (carpeta / "paquete.json").write_text(
        json.dumps(p, indent=2, ensure_ascii=False, sort_keys=True) + "\n", "utf-8"
    )


def _editar(carpeta, ruta, cambio):
    f = carpeta / ruta
    doc = json.loads(f.read_text("utf-8"))
    cambio(doc)
    f.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", "utf-8")
    _reescribir_indice(carpeta)


def test_roles_aditivos_y_paquete_valido(paquete):
    carpeta, p = paquete
    roles = {a["ruta"]: a["rol"] for a in p["archivos"]}
    assert {roles[d["archivo"]] for d in p["derivados_topo"]} == {"DERIVADO_TOPO"}
    assert {roles[d["salida"]] for d in p["derivados_topo"]} == {"MDT_COG", "CURVAS_GEOJSON"}
    assert {roles[q["archivo"]] for q in p["qa_control"]} == {"QA_CONTROL"}
    assert ROLES_NUEVOS <= set(roles.values())
    assert contratos.errores("project-package-1", p) == []
    assert armar.validar(carpeta) == []
    assert any("no afirma que se cumpla" in t for t in p["que_no_demuestra"])
    assert p["qa_control"][0]["estado"] == "CALCULADO"


def test_el_paquete_por_defecto_no_cambia_ni_cambia_su_indice(tmp_path):
    a = armar.armar_fx(tmp_path / "a")
    b = armar.armar_fx(tmp_path / "b")
    assert "derivados_topo" not in a and "qa_control" not in a
    assert not any(x["rol"] in ROLES_NUEVOS for x in a["archivos"])
    assert a["indice_sha256"] == b["indice_sha256"]
    assert armar.armar_fx(tmp_path / "c", topografia=True)["indice_sha256"] != a["indice_sha256"]


def test_es_determinista(tmp_path):
    uno = armar.armar_fx(tmp_path / "u", topografia=True)["indice_sha256"]
    dos = armar.armar_fx(tmp_path / "d", topografia=True)["indice_sha256"]
    assert uno == dos


def test_con_marcos_el_marco_de_los_derivados_esta_entre_ellos(paquete_con_marcos):
    carpeta, p = paquete_con_marcos
    assert armar.validar(carpeta) == []
    marcos = {contratos.cargar_json(carpeta / r)["id"] for r in p["marcos"]}
    marco = contratos.cargar_json(carpeta / p["derivados_topo"][0]["archivo"])["marco_id"]
    assert marco in marcos


def test_marco_ajeno_a_los_marcos_del_paquete_falla(paquete_con_marcos, tmp_path):
    c = _copia(paquete_con_marcos, tmp_path)
    ruta = paquete_con_marcos[1]["derivados_topo"][0]["archivo"]
    _editar(c, ruta, lambda d: d.update(marco_id="FX-MARCO-99"))
    assert any("no está entre los marcos" in x for x in armar.validar(c))


def test_derivado_con_sha_de_salida_distinto_falla(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    ruta = paquete[1]["derivados_topo"][0]["archivo"]
    _editar(c, ruta, lambda d: d["salida"].update(sha256="0" * 64))
    assert any("salida.sha256 no coincide" in x for x in armar.validar(c))


def test_producto_alterado_se_detecta_por_integridad(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    mdt = c / paquete[1]["derivados_topo"][0]["salida"]
    mdt.write_bytes(mdt.read_bytes() + b"x")
    assert any("SHA-256 no coincide" in x for x in armar.validar(c))


def test_es_fixture_incoherente_falla(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    ruta = paquete[1]["qa_control"][0]["archivo"]
    _editar(c, ruta, lambda d: d.update(es_fixture=False))
    problemas = armar.validar(c)
    assert problemas  # el contrato ya frena parámetros FIXTURE en un informe real


def test_derivado_real_en_paquete_fixture_falla(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    ruta = paquete[1]["derivados_topo"][1]["archivo"]

    def a_real(d):
        d["es_fixture"] = False
        for prm in d["parametros"]:
            prm["fuente"] = "Fuente citada de prueba"

    _editar(c, ruta, a_real)
    assert any("es_fixture del derivado difiere" in x for x in armar.validar(c))


def test_qa_sin_su_mdt_en_el_paquete_falla(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    _editar(
        c, paquete[1]["qa_control"][0]["archivo"], lambda d: d["origen"].update(mdt_sha256="1" * 64)
    )
    assert any("no está entre los derivados" in x for x in armar.validar(c))


def test_estado_declarado_distinto_del_del_qa_falla(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    p = contratos.cargar_json(c / "paquete.json")
    p["qa_control"][0]["estado"] = "NO_EVALUADO"
    (c / "paquete.json").write_text(
        json.dumps(p, indent=2, ensure_ascii=False, sort_keys=True) + "\n", "utf-8"
    )
    assert any("declarado" in x for x in armar.validar(c))


def test_tipo_declarado_distinto_del_derivado_falla(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    ruta = paquete[1]["derivados_topo"][0]["archivo"]
    _editar(c, ruta, lambda d: d.update(tipo="CURVAS"))
    assert any("tipo CURVAS" in x for x in armar.validar(c))


def test_rol_equivocado_de_un_archivo_topografico_falla(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    p = contratos.cargar_json(c / "paquete.json")
    ruta_mdt = p["derivados_topo"][0]["salida"]
    for a in p["archivos"]:
        if a["ruta"] == ruta_mdt:
            a["rol"] = "CURVAS_GEOJSON"
    p["indice_sha256"] = armar.indice_sha256(p["archivos"])
    (c / "paquete.json").write_text(
        json.dumps(p, indent=2, ensure_ascii=False, sort_keys=True) + "\n", "utf-8"
    )
    assert any("se esperaba MDT_COG" in x for x in armar.validar(c))


def test_contrato_rechaza_rol_inventado_y_derivado_sin_salida(paquete):
    p = json.loads(json.dumps(paquete[1]))
    p["archivos"][0]["rol"] = "ROL_INVENTADO"
    assert contratos.errores("project-package-1", p)
    p = json.loads(json.dumps(paquete[1]))
    p["derivados_topo"][0].pop("salida")
    assert contratos.errores("project-package-1", p)


def test_cli_arma_y_valida_con_topografia(tmp_path, capsys):
    assert cli.main(["armar", "--fx", "--salida", str(tmp_path / "p"), "--con-topografia"]) == 0
    assert cli.main(["validar", "--paquete", str(tmp_path / "p")]) == 0
    assert "OK" in capsys.readouterr().out


def test_los_fixtures_de_topografia_del_paquete_existen_y_validan():
    base = armar.DIR_TOPO_FX
    for nombre in ("derivado_mdt.json", "derivado_curvas.json"):
        assert contratos.errores("topo-derivative-1", contratos.cargar_json(base / nombre)) == []
    assert contratos.errores("qa-control-1", contratos.cargar_json(base / "qa_control.json")) == []
    assert Path(base / "mdt_fx.tif").stat().st_size > 0
