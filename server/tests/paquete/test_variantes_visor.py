"""E24b T1: variantes de datos del visor, una por estado de georreferencia, y R2 sobre las georef del paquete."""

import json
import shutil

import pytest
from jej_kernel import contratos, georref_estado
from jej_paquete import armar

NOMBRES = (*georref_estado.ESTADOS, "VISOR")


@pytest.fixture(scope="module")
def variantes(tmp_path_factory):
    base = tmp_path_factory.mktemp("var")
    return {n: (base / n, armar.armar_fx(base / n, variante=n, hidraulica=False)) for n in NOMBRES}


def _reescribir(carpeta, ruta, cambio):
    doc = json.loads((carpeta / ruta).read_text("utf-8"))
    cambio(doc)
    (carpeta / ruta).write_text(json.dumps(doc, ensure_ascii=False) + "\n", "utf-8")
    p = contratos.cargar_json(carpeta / "paquete.json")
    for a in p["archivos"]:
        datos = (carpeta / a["ruta"]).read_bytes()
        a["sha256"], a["tamano_bytes"] = armar.sha_bytes(datos), len(datos)
    p["indice_sha256"] = armar.indice_sha256(p["archivos"])
    (carpeta / "paquete.json").write_text(json.dumps(p) + "\n", "utf-8")


@pytest.mark.parametrize("nombre", NOMBRES)
def test_la_variante_valida(variantes, nombre):
    carpeta, p = variantes[nombre]
    assert armar.validar(carpeta) == []
    geo = contratos.cargar_json(carpeta / "georef.json")
    assert geo["marco_levantamiento_id"]
    if nombre != "VISOR":
        assert geo["estado_georreferencia"] == nombre
        assert p["georeferencia"]["validada"] is None
        assert not (carpeta / "georef-validada.json").exists()


def test_visor_trae_marcos_1_y_6(variantes):
    carpeta, p = variantes["VISOR"]
    assert p["marcos"] == ["marcos/FX-MARCO-1.json", "marcos/FX-MARCO-6.json"]
    assert contratos.cargar_json(carpeta / "georef.json")["marco_levantamiento_id"] == "FX-MARCO-1"
    validada = contratos.cargar_json(carpeta / "georef-validada.json")
    assert validada["marco_levantamiento_id"] == "FX-MARCO-6"


def test_origen_rotacion_y_escala_no_cambian(variantes):
    base = contratos.cargar_json(contratos.DIR_FIXTURES / "linea_fx" / "georef_fx.json")
    for carpeta, _ in variantes.values():
        geo = contratos.cargar_json(carpeta / "georef.json")
        for k in ("origen", "rotacion_deg", "factor_escala"):
            assert geo[k] == base[k], k


def test_dos_corridas_dan_el_mismo_indice(variantes, tmp_path):
    for nombre, (_, p) in variantes.items():
        otra = armar.armar_fx(tmp_path / nombre, variante=nombre, hidraulica=False)
        assert otra["indice_sha256"] == p["indice_sha256"], nombre


def test_la_c1_con_vinculo_del_oraculo_tiene_el_mismo_resumen_que_la_base(variantes):
    """E24b T6: llevar v2 al marco vinculado no cambia lo que se informa."""
    oraculo = contratos.RAIZ / "web-viewer" / "test" / "datos" / "comparacion_vinculo_kernel.json"
    base = contratos.cargar_json(variantes["VISOR"][0] / "comparacion-v1-v2.json")
    assert contratos.cargar_json(oraculo)["resumen"] == base["resumen"]


def test_variante_incompatible_con_marcos(tmp_path):
    with pytest.raises(armar.ErrorPaquete):
        armar.armar_fx(tmp_path / "p", variante="VISOR", marcos=True)


def _copia(variantes, tmp_path, nombre="EPSG_VALIDADO"):
    destino = tmp_path / "c"
    shutil.copytree(variantes[nombre][0], destino)
    return destino


def test_control_negativo_sin_el_marco(variantes, tmp_path):
    c = _copia(variantes, tmp_path)
    p = contratos.cargar_json(c / "paquete.json")
    p["marcos"] = []
    p["archivos"] = [a for a in p["archivos"] if a["rol"] != "MARCO_LEVANTAMIENTO"]
    (c / "marcos" / "FX-MARCO-6.json").unlink()
    p["indice_sha256"] = armar.indice_sha256(p["archivos"])
    (c / "paquete.json").write_text(json.dumps(p) + "\n", "utf-8")
    assert any("no está en el paquete" in x for x in armar.validar(c))


def test_control_negativo_estado_copiado_distinto(variantes, tmp_path):
    c = _copia(variantes, tmp_path)
    _reescribir(c, "georef.json", lambda d: d.update(estado_georreferencia="EPSG_DECLARADO"))
    assert any("distinto del derivado" in x for x in armar.validar(c))


def test_control_negativo_marco_ausente(variantes, tmp_path):
    c = _copia(variantes, tmp_path)
    _reescribir(c, "georef.json", lambda d: d.update(marco_levantamiento_id="FX-MARCO-2"))
    assert any("FX-MARCO-2 no está en el paquete" in x for x in armar.validar(c))
