"""La unidad declarada (la del proyecto) frente a la del archivo (ADR 0055). Datos FIXTURE.

Necesita PDAL y pyproj (entornos `geo` y `conversion`). En ellos, que falte uno es una falla, no una omisión.
"""

import importlib
import json
import os
import subprocess
import sys

import numpy as np
import pytest

_exige = os.environ.get("PIXI_ENVIRONMENT_NAME") in ("geo", "conversion")
_importar = importlib.import_module if _exige else pytest.importorskip
pdal = _importar("pdal")
pyproj = _importar("pyproj")
from jej_paquete.carpeta import EntradaInvalida  # noqa: E402
from jej_worker import conversor  # noqa: E402
from jej_worker.preparar import nube, unidad_declarada  # noqa: E402

from tests.topo.test_preparar_nube import UNIDAD_M, _nube, _preparar  # noqa: E402

PIE = {"nombre": "pie internacional", "factor_a_m": 0.3048, "fuente": "FIXTURE"}
PIE_EEUU = {"nombre": "pie topográfico de EE. UU.", "factor_a_m": 1200 / 3937, "fuente": "FIXTURE"}
# CRS FIXTURE: proyecciones locales sin datum real; solo importan sus unidades
TM = "+proj=tmerc +lat_0=0 +lon_0=-70 +k=1 +x_0=500000 +y_0=10000000 +ellps=GRS80"


def _las(ruta, srs: str | None):
    a = np.zeros(3, dtype=[("X", "f8"), ("Y", "f8"), ("Z", "f8")])
    a["X"], a["Y"], a["Z"] = [1.0, 2.0, 3.0], [1.0, 2.0, 3.0], [1.0, 2.0, 3.0]
    w = {"type": "writers.las", "filename": str(ruta), "minor_version": 4, "dataformat_id": 6}
    w |= {f"scale_{e}": 0.001 for e in "xyz"}
    if srs:
        w["a_srs"] = srs
    pdal.Pipeline(json.dumps([w]), arrays=[a]).execute()
    return ruta


def _wkt(proj4: str) -> str:
    return pyproj.CRS.from_proj4(proj4).to_wkt("WKT1_GDAL")


def _comprobar(ruta, unidad, trae_crs=True):
    return unidad_declarada.comprobar(ruta, "LAS", trae_crs, unidad)


def test_sin_crs_usa_la_unidad_del_proyecto(tmp_path):
    ruta = _las(tmp_path / "a.las", None)
    assert _comprobar(ruta, UNIDAD_M, trae_crs=False) == []
    assert _comprobar(ruta, PIE, trae_crs=False) == []


@pytest.mark.parametrize(
    ("unidades", "declarada"), [("m", UNIDAD_M), ("ft", PIE), ("us-ft", PIE_EEUU)]
)
def test_misma_unidad_continua(tmp_path, unidades, declarada):
    ruta = _las(tmp_path / "a.las", _wkt(f"{TM} +units={unidades}"))
    assert _comprobar(ruta, declarada) == []


@pytest.mark.parametrize(
    ("unidades", "declarada", "texto"),
    [
        ("ft", UNIDAD_M, "declara pie internacional y el proyecto usa metre"),
        ("m", PIE, "declara metro y el proyecto usa pie internacional"),
        # el pie internacional y el topográfico difieren en 2 millonésimas: se rechaza
        ("ft", PIE_EEUU, "declara pie internacional"),
        ("us-ft", PIE, "declara pie topográfico"),
    ],
)
def test_otra_unidad_falla(tmp_path, unidades, declarada, texto):
    ruta = _las(tmp_path / "a.las", _wkt(f"{TM} +units={unidades}"))
    with pytest.raises(EntradaInvalida, match=texto):
        _comprobar(ruta, declarada)


def test_vertical_distinta_de_la_horizontal_falla(tmp_path):
    horizontal = pyproj.CRS.from_proj4(f"{TM} +units=m").to_wkt("WKT1_GDAL")
    vertical = (
        'VERT_CS["FIXTURE alturas",VERT_DATUM["FIXTURE",2005],UNIT["foot",0.3048],AXIS["Up",UP]]'
    )
    ruta = _las(tmp_path / "a.las", f'COMPD_CS["FIXTURE compuesto",{horizontal},{vertical}]')
    with pytest.raises(EntradaInvalida, match="declara pie internacional y el proyecto usa metre"):
        _comprobar(ruta, UNIDAD_M)


def test_grados_falla(tmp_path):
    ruta = _las(tmp_path / "a.las", _wkt("+proj=longlat +ellps=GRS80"))
    with pytest.raises(EntradaInvalida, match="El archivo parece estar en grados"):
        _comprobar(ruta, UNIDAD_M)


def test_crs_ilegible_continua_con_aviso(tmp_path, monkeypatch):
    ruta = _las(tmp_path / "a.las", _wkt(f"{TM} +units=m"))
    monkeypatch.setattr(unidad_declarada, "_wkt", lambda origen: "esto no es un WKT")
    assert _comprobar(ruta, UNIDAD_M) == [unidad_declarada.AVISO_ILEGIBLE]


def test_e57_exige_metro(tmp_path):
    assert unidad_declarada.comprobar(tmp_path / "x.e57", "E57", False, UNIDAD_M) == []
    with pytest.raises(EntradaInvalida, match="va en metros"):
        unidad_declarada.comprobar(tmp_path / "x.e57", "E57", False, PIE)


def test_la_preparacion_rechaza_sin_salida(tmp_path):
    origen = _las(tmp_path / "pies.las", _wkt(f"{TM} +units=ft"))
    with pytest.raises(EntradaInvalida, match="declara pie internacional"):
        _preparar(tmp_path, origen)
    assert not (tmp_path / "paquete").exists()


def test_control_mismo_factor_mismo_conteo_y_huella(tmp_path, monkeypatch):
    """El contraste no cambia la fórmula: con y sin él, los mismos puntos publicados."""
    origen = _nube(tmp_path)
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    con = _preparar(tmp_path / "a", origen)
    monkeypatch.setattr(unidad_declarada, "comprobar", lambda *a: [])
    sin = _preparar(tmp_path / "b", origen)
    assert con["nube"] == sin["nube"] and con["archivos"] == sin["archivos"]


def _las_paso(ruta, srs: str | None, paso: float, version: int = 4):
    """LAS FIXTURE con valores de longitud y latitud y el paso que se pida."""
    a = np.zeros(3, dtype=[("X", "f8"), ("Y", "f8"), ("Z", "f8")])
    a["X"], a["Y"] = [-70.0, -70.001, -70.002], [-33.0, -33.001, -33.002]
    w = {
        "type": "writers.las",
        "filename": str(ruta),
        "minor_version": version,
        "dataformat_id": 6 if version == 4 else 1,
    }
    w |= {f"scale_{e}": paso for e in "xyz"} | {"offset_x": -70.0, "offset_y": -33.0}
    if srs:
        w["a_srs"] = srs
    pdal.Pipeline(json.dumps([w]), arrays=[a]).execute()
    return ruta


def _motivo(tmp_path, origen) -> str:
    with pytest.raises(EntradaInvalida) as e:
        _preparar(tmp_path, origen)
    assert not (tmp_path / "salida" / "paq").exists()
    return str(e.value)


@pytest.mark.parametrize(
    ("srs", "version"),
    [(_wkt("+proj=longlat +ellps=GRS80"), 4), ("EPSG:4326", 2)],  # WKT y claves GeoTIFF
)
def test_grados_declarados_con_paso_fino_dicen_grados(tmp_path, srs, version):
    origen = _las_paso(tmp_path / "g.las", srs, 1e-7, version)
    assert _motivo(tmp_path, origen) == unidad_declarada.MSJ_GRADOS


@pytest.mark.parametrize("srs", [None, _wkt(f"{TM} +units=m")])
def test_sin_grados_declarados_solo_dice_que_el_paso_no_es_compatible(tmp_path, srs):
    """Control negativo: los valores parecen grados, pero el archivo no lo declara."""
    origen = _las_paso(tmp_path / "p.las", srs, 1e-7)
    motivo = _motivo(tmp_path, origen)
    assert motivo == nube.MSJ_PASO
    assert "grados" not in motivo


# El lector nativo puede caerse con un LAZ cortado en vez de lanzar (visto en Linux): se prepara en un
# proceso aparte, como en producción, donde el supervisor informa esa caída como «LECTURA».
_HIJO = """
import pathlib, sys
import django
django.setup()
from jej_paquete.carpeta import EntradaInvalida
from tests.topo.test_preparar_nube import _preparar
try:
    _preparar(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))
except EntradaInvalida as e:
    pathlib.Path(sys.argv[3]).write_text(str(e), encoding="utf-8")
"""


@pytest.mark.parametrize("parte", [0.999, 0.5, 0.05, 0.01])
def test_laz_truncado_dice_que_esta_danado(tmp_path, parte):
    origen = _nube(tmp_path)
    datos = origen.read_bytes()
    origen.write_bytes(datos[: int(len(datos) * parte)])
    motivo = tmp_path / "motivo.txt"
    hijo = subprocess.run(
        [sys.executable, "-c", _HIJO, str(tmp_path), str(origen), str(motivo)],
        env=os.environ | {"PYTHONPATH": os.pathsep.join(sys.path)},
        timeout=120,
    )
    if hijo.returncode in conversor._CAIDA_LECTURA:
        return
    assert hijo.returncode == 0
    assert motivo.read_text(encoding="utf-8") == nube.MSJ_DANADO
    assert not (tmp_path / "salida" / "paq").exists()


def test_solo_el_laz_se_da_por_danado(tmp_path, monkeypatch):
    """Control negativo: en un LAS, un error de lectura sigue siendo el que era."""
    origen = _las(tmp_path / "a.las", None)

    def falla(*a):
        raise RuntimeError("FIXTURE")

    monkeypatch.setattr(nube, "_medir", falla)
    with pytest.raises(RuntimeError, match="FIXTURE"):
        _preparar(tmp_path, origen)
