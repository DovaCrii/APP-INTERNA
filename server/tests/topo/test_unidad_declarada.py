"""La unidad declarada (la del proyecto) frente a la del archivo (ADR 0055). Datos FIXTURE.

Necesita PDAL y pyproj (entornos `geo` y `conversion`). En ellos, que falte uno es una falla, no una omisión.
"""

import importlib
import json
import os

import numpy as np
import pytest

_exige = os.environ.get("PIXI_ENVIRONMENT_NAME") in ("geo", "conversion")
_importar = importlib.import_module if _exige else pytest.importorskip
pdal = _importar("pdal")
pyproj = _importar("pyproj")
from jej_paquete.carpeta import EntradaInvalida  # noqa: E402
from jej_worker.preparar import unidad_declarada  # noqa: E402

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
    with pytest.raises(EntradaInvalida, match="grados"):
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
