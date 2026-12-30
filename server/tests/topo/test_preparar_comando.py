"""`python -m jej_worker.preparar`: todo se declara, nada se supone. Datos sintéticos (FIXTURE).

Las pruebas de argumentos corren en cualquier entorno; las que preparan paquetes necesitan `geo`.
"""

import importlib.util
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import pytest
from jej_worker.preparar import __main__ as comando
from jej_worker.preparar import ifc, nube

RAIZ = Path(__file__).resolve().parents[3]

NUBE = {
    "--id": "FX-PAQ-CMD-1",
    "--unidad": "metre",
    "--factor-a-m": "1.0",
    "--fuente-unidad": "FIXTURE",
    "--convertidor": "convertidor_fx.exe",
    "--version-convertidor": "FIXTURE-0",
}
IFC = {
    "--id": "FX-PAQ-CMD-2",
    "--tolerancia-lineal-m": "0.001",  # FIXTURE
    "--tolerancia-angular-rad": str(math.radians(20)),  # FIXTURE
    "--fuente-tolerancias": "FIXTURE",
    "--elementos-por-bloque": "500",  # FIXTURE
}
TIPOS = {"nube": NUBE, "ifc": IFC}


def _argv(tipo, origen, destino, *, sin=None, clase="--fixture", **cambios):
    opciones = TIPOS[tipo] | {"--" + k.replace("_", "-"): v for k, v in cambios.items()}
    argv = [tipo, str(origen), str(destino)]
    argv += [clase] if clase and sin != "clase" else []
    return argv + [x for k, v in opciones.items() if k != sin for x in (k, v)]


@pytest.fixture
def preparados(monkeypatch):
    """Sustituye las dos preparaciones y anota con qué se llamaron."""
    llamadas = []

    def anotar(origen, destino, **kw):
        llamadas.append(kw)
        return {"id": kw["id_paquete"], "tipo": "FIXTURE", "que_no_demuestra": []}

    monkeypatch.setattr(nube, "preparar", anotar)
    monkeypatch.setattr(ifc, "preparar", anotar)
    return llamadas


def _origen(tmp_path):
    ruta = tmp_path / "origen_fx.bin"
    ruta.write_bytes(b"FIXTURE")
    return ruta


@pytest.mark.parametrize("tipo", TIPOS)
def test_con_todo_declarado_entrega_cada_valor(tmp_path, preparados, tipo):
    assert comando.main(_argv(tipo, _origen(tmp_path), tmp_path / "paq")) == 0
    (kw,) = preparados
    assert kw["es_fixture"] is True and kw["id_paquete"] == TIPOS[tipo]["--id"]
    if tipo == "nube":
        assert kw["unidad_lineal"] == {"nombre": "metre", "factor_a_m": 1.0, "fuente": "FIXTURE"}
    else:
        assert kw["tolerancia_lineal_m"] == 0.001 and kw["fuente_tolerancias"] == "FIXTURE"


@pytest.mark.parametrize(
    "tipo,falta",
    [(t, f) for t, opciones in TIPOS.items() for f in [*opciones, "clase"]],
)
def test_control_si_falta_uno_no_prepara(tmp_path, preparados, capsys, tipo, falta):
    with pytest.raises(SystemExit) as salida:
        comando.main(_argv(tipo, _origen(tmp_path), tmp_path / "paq", sin=falta))
    assert salida.value.code == 2 and preparados == [] and not (tmp_path / "paq").exists()
    assert ("--fixture" if falta == "clase" else falta) in capsys.readouterr().err


def test_ninguna_opcion_tiene_valor_por_defecto():
    (tipos,) = [a for a in comando.analizador()._actions if a.dest == "tipo"]
    for nombre, p in tipos.choices.items():
        propias = [a for a in p._actions if a.option_strings and a.dest != "help"]
        assert propias, nombre
        assert all(a.default is None for a in propias), nombre
        # `--plazo-s` es el único opcional: sin él no hay plazo (no se supone uno)
        assert all(a.required for a in propias if a.dest not in ("es_fixture", "plazo_s")), nombre
        assert any(g.required for g in p._mutually_exclusive_groups), nombre


def test_fixture_y_real_a_la_vez_no_prepara(tmp_path, preparados):
    with pytest.raises(SystemExit):
        comando.main([*_argv("nube", _origen(tmp_path), tmp_path / "paq"), "--real"])
    assert preparados == []


def test_origen_inexistente_no_prepara(tmp_path, preparados, capsys):
    assert comando.main(_argv("nube", tmp_path / "no_esta.las", tmp_path / "paq")) == 1
    assert preparados == [] and "no existe" in capsys.readouterr().err


@pytest.mark.parametrize(
    "tipo,cambios,texto",
    [
        ("nube", {"factor_a_m": "0"}, "factor_a_m"),
        ("nube", {"fuente_unidad": "  "}, "unidad_lineal"),
        ("ifc", {"tolerancia_lineal_m": "0"}, "tolerancia_lineal_m"),
        ("ifc", {"fuente_tolerancias": " "}, "fuentes"),
    ],
)
def test_valor_vacio_o_invalido_no_prepara(tmp_path, capsys, tipo, cambios, texto):
    pytest.importorskip("pdal" if tipo == "nube" else "ifcopenshell.geom")
    exe = tmp_path / "convertidor_fx.exe"
    exe.write_bytes(b"FIXTURE")
    if tipo == "nube":
        cambios = {"convertidor": str(exe)} | cambios
    argv = _argv(tipo, _origen(tmp_path), tmp_path / "paq", **cambios)
    assert comando.main(argv) == 1
    assert texto in capsys.readouterr().err and not (tmp_path / "paq").exists()


def _como_modulo(*argv):
    entorno = os.environ | {
        "PYTHONPATH": os.pathsep.join([str(RAIZ / "server"), str(RAIZ / "worker")]),
        "PYTHONUTF8": "1",
    }
    return subprocess.run(
        [sys.executable, "-m", "jej_worker.preparar", *argv],
        env=entorno,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_como_modulo_sin_argumentos_no_hace_nada():
    r = _como_modulo()
    assert r.returncode == 2 and "nube" in r.stderr


@pytest.mark.skipif(
    not os.environ.get("JEJ_POTREECONVERTER"), reason="sin PotreeConverter (JEJ_POTREECONVERTER)"
)
def test_nube_de_punta_a_punta_con_el_convertidor_real(tmp_path):
    pdal = pytest.importorskip("pdal")
    np = pytest.importorskip("numpy")
    a = np.zeros(1000, dtype=[("X", "f8"), ("Y", "f8"), ("Z", "f8"), ("Intensity", "u2")])
    a["X"], a["Y"], a["Z"] = np.arange(1000) * 0.01, np.arange(1000) % 7, np.arange(1000) % 3
    a["Intensity"] = 100
    origen = tmp_path / "fx.laz"
    w = {"type": "writers.las", "filename": str(origen), "minor_version": 4, "dataformat_id": 6}
    for eje in "xyz":
        w[f"scale_{eje}"], w[f"offset_{eje}"] = 0.001, 0.0
    pdal.Pipeline(json.dumps([w]), arrays=[a]).execute()
    cambios = {"convertidor": os.environ["JEJ_POTREECONVERTER"], "version_convertidor": "2.1.5"}
    r = _como_modulo(*_argv("nube", origen, tmp_path / "paq", **cambios))
    assert r.returncode == 0, r.stderr
    m = json.loads((tmp_path / "paq" / "paquete.json").read_text(encoding="utf-8"))
    assert m["nube"]["puntos_publicados_adim"] == 1000 and m["es_fixture"] is True


def test_ifc_de_punta_a_punta(tmp_path):
    pytest.importorskip("ifcopenshell.geom")
    # las pruebas no son un paquete: el armador de IFC sintéticos se carga por su ruta
    spec = importlib.util.spec_from_file_location(
        "ifc_fx", Path(__file__).with_name("test_preparar_ifc.py")
    )
    ifc_fx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ifc_fx)

    modelo = ifc_fx.Modelo()
    modelo.columna()
    origen = modelo.guardar(tmp_path / "nave_fx.ifc")
    assert comando.main(_argv("ifc", origen, tmp_path / "paq")) == 0
    m = json.loads((tmp_path / "paq" / "paquete.json").read_text(encoding="utf-8"))
    assert m["tipo"] == "IFC" and m["ifc"]["elementos_publicados_adim"] == 1


@pytest.mark.parametrize("malo", ["0", "-5", "diez", "1.5"])
def test_un_plazo_que_no_es_entero_positivo_no_prepara(tmp_path, preparados, capsys, malo):
    argv = [*_argv("nube", _origen(tmp_path), tmp_path / "paq"), "--plazo-s", malo]
    with pytest.raises(SystemExit) as salida:
        comando.main(argv)
    assert salida.value.code == 2 and preparados == [] and "--plazo-s" in capsys.readouterr().err


def test_al_vencer_el_plazo_el_convertidor_se_detiene(tmp_path):
    # FIXTURE: hace de convertidor el propio Python, que ejecuta como programa la «nube» y se queda esperando
    guion = tmp_path / "lento.py"
    guion.write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
    correr = nube._potreeconverter(Path(sys.executable), 1)
    with pytest.raises(nube.ErrorConversion, match="plazo de 1 s"):
        correr(guion, tmp_path / "salida", [])


def test_sin_plazo_se_avisa(tmp_path, caplog):
    guion = tmp_path / "rapido.py"
    guion.write_text("", encoding="utf-8")
    nube._potreeconverter(Path(sys.executable))(guion, tmp_path / "salida", [])
    assert "sin plazo declarado" in caplog.text
