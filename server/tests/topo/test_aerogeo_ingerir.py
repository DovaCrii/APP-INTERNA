"""T10 (ADR 0034): adaptador AeroGeo por manifiesto y huella. Todo sintético; no importa código de AeroGeo."""

import ast
import copy
import json
from pathlib import Path

import pytest
from jej_kernel import georref_estado
from jej_worker import aerogeo_ingerir as ai

FX = Path(__file__).resolve().parents[3] / "scripts" / "datos_fx" / "aerogeo"
PROC = {"tipo": "ARBOL", "version": "0.0.0-fixture", "sha256": "ab" * 32}


def _doc(nombre):
    return json.loads((FX / nombre).read_text(encoding="utf-8"))


def _escribir(tmp_path, doc, nombre="doc.json"):
    f = tmp_path / nombre
    f.write_text(json.dumps(doc), encoding="utf-8")
    return f


def test_plano_local_confirmado_es_candidato_caso_c_y_no_sube_el_estado():
    r = ai.ingerir(FX / "plano_local_fx.json", procedencia=PROC)
    assert r["tipo"] == "PLANO_LOCAL_AEROGEO" and r["estado"] == "CANDIDATO"
    assert r["estado_georreferencia"] == "PENDIENTE_DECLARAR"
    assert r["estado_georreferencia"] not in georref_estado.ABSOLUTOS
    c = r["candidato"]
    assert c["caso_sugerido"] == "C"
    assert c["sistema_local"]["plano_local_huella_sha256"] == "1" * 64
    assert r["archivo"]["sha256"] in c["sistema_local"]["fuente"]
    # Un EPSG ficticio no se rechaza: la plataforma no valida EPSG ni datum.
    assert c["base_2d"] == 990002
    assert r["procedencia"]["sha256"] == PROC["sha256"] and r["procedencia"]["licencia"] == "MIT"


def test_plano_borrador_se_avisa_y_no_arrastra_confirmacion(tmp_path):
    d = _doc("plano_local_fx.json")
    d["estado"], d["confirmacion"] = "borrador", None
    r = ai.ingerir(_escribir(tmp_path, d), procedencia=PROC)
    assert r["candidato"]["confirmacion_aerogeo"] is None
    assert any("borrador" in a for a in r["avisos"])


def test_manifiesto_es_candidato_sin_rutas_locales_ni_estado_alto():
    r = ai.ingerir(FX / "manifiesto_vuelo_fx.json", procedencia=PROC)
    assert r["tipo"] == "MANIFIESTO_AEROGEO" and r["estado_georreferencia"] == "PENDIENTE_DECLARAR"
    assert r["candidato"]["referencia_candidata"]["marco"] == "FIXTURE-MARCO"
    assert r["candidato"]["entradas"][0]["nombre"] == "rover.obs"
    assert "Users" not in json.dumps(r) and "C:" not in json.dumps(r)
    assert any("confirmaciones" in a for a in r["avisos"])
    assert r["verificacion"]["estado"] == "NO_VERIFICADO"


def test_manifiesto_rechazado_no_entrega_referencia(tmp_path):
    d = _doc("manifiesto_vuelo_fx.json")
    d.update(estado="rechazado", motivo="x", codigo_motivo="base-sin-confirmar", salidas=[])
    r = ai.ingerir(_escribir(tmp_path, d), procedencia=PROC)
    assert r["candidato"]["referencia_candidata"] is None


def test_archivos_de_salida_se_contrastan_por_sha(tmp_path):
    salida = tmp_path / "salida"
    salida.mkdir()
    (salida / "pos.txt").write_bytes(b"datos sinteticos")
    d = _doc("manifiesto_vuelo_fx.json")
    d["archivos_salida"] = [{"ruta": "pos.txt", "sha256": ai.sha256_bytes(b"datos sinteticos")}]
    f = _escribir(tmp_path, d)
    r = ai.ingerir(f, procedencia=PROC, carpeta_salida=salida)
    assert r["verificacion"]["estado"] == "COINCIDE"
    # Control negativo: un byte distinto, o un archivo ausente, rechazan el manifiesto.
    (salida / "pos.txt").write_bytes(b"datos sinteticoz")
    with pytest.raises(ai.ErrorIngesta, match="SHA_DISTINTO"):
        ai.ingerir(f, procedencia=PROC, carpeta_salida=salida)
    (salida / "pos.txt").unlink()
    with pytest.raises(ai.ErrorIngesta, match="AUSENTE"):
        ai.ingerir(f, procedencia=PROC, carpeta_salida=salida)


@pytest.mark.parametrize("ruta", ["../fuera.txt", "/abs.txt", "C:/x.txt", "a\\b.txt"])
def test_rutas_de_salida_inseguras_se_rechazan(tmp_path, ruta):
    d = _doc("manifiesto_vuelo_fx.json")
    d["archivos_salida"] = [{"ruta": ruta, "sha256": "0" * 64}]
    with pytest.raises(ai.ErrorIngesta, match="insegura"):
        ai.ingerir(_escribir(tmp_path, d), procedencia=PROC)


def test_documentos_no_admitidos_se_rechazan(tmp_path):
    d = _doc("manifiesto_vuelo_fx.json")
    d.pop("esquema")  # manifiesto v0
    with pytest.raises(ai.ErrorIngesta, match="no admitido"):
        ai.ingerir(_escribir(tmp_path, d), procedencia=PROC)
    d["esquema"] = "aerogeo/otro@1"
    with pytest.raises(ai.ErrorIngesta, match="no admitido"):
        ai.ingerir(_escribir(tmp_path, d), procedencia=PROC)
    (tmp_path / "x.json").write_text("no es json", encoding="utf-8")
    with pytest.raises(ai.ErrorIngesta, match="no es JSON"):
        ai.ingerir(tmp_path / "x.json", procedencia=PROC)
    incompleto = _doc("plano_local_fx.json")
    incompleto.pop("marco")
    with pytest.raises(ai.ErrorIngesta, match="faltan campos"):
        ai.ingerir(_escribir(tmp_path, incompleto), procedencia=PROC)
    mala = copy.deepcopy(_doc("plano_local_fx.json"))
    mala["huella_sha256"] = "XYZ"
    with pytest.raises(ai.ErrorIngesta, match="huella"):
        ai.ingerir(_escribir(tmp_path, mala), procedencia=PROC)


@pytest.mark.parametrize(
    "proc",
    [
        {},
        {"tipo": "ARBOL", "version": "1", "sha256": "no"},
        {"tipo": "OTRO", "version": "1", "sha256": "ab" * 32},
        {"tipo": "WHEEL", "version": " ", "sha256": "ab" * 32},
    ],
)
def test_sin_procedencia_completa_no_se_ingiere(proc):
    with pytest.raises(ai.ErrorIngesta):
        ai.ingerir(FX / "plano_local_fx.json", procedencia=proc)


def test_sha256_arbol_es_determinista_y_sensible_al_contenido(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "m.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("hola", encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "m.pyc").write_bytes(b"\x00")
    h1 = ai.sha256_arbol(tmp_path)
    assert h1 == ai.sha256_arbol(tmp_path)
    (tmp_path / "__pycache__" / "m.pyc").write_bytes(b"\x01")  # los cachés no entran
    assert ai.sha256_arbol(tmp_path) == h1
    (tmp_path / "b.txt").write_text("hola!", encoding="utf-8")
    assert ai.sha256_arbol(tmp_path) != h1


def test_el_adaptador_no_importa_codigo_de_aerogeo():
    arbol = ast.parse(Path(ai.__file__).read_text(encoding="utf-8"))
    importados = {
        n.module if isinstance(n, ast.ImportFrom) else a.name
        for n in ast.walk(arbol)
        if isinstance(n, (ast.Import, ast.ImportFrom))
        for a in (n.names if isinstance(n, ast.Import) else [n])
    }
    assert not any(m and m.split(".")[0].lower() == "aerogeo" for m in importados)
