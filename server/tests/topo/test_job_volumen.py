"""T7 (ADR 0034): volúmenes entre dos MDT generados por el job topo_mdt. Necesita PDAL y GDAL (entorno `geo`)."""

import numpy as np
import pytest

pytest.importorskip("pdal")
pytest.importorskip("osgeo.gdal")
from jej_worker import topo_mdt, topo_volumen  # noqa: E402

from .constructor import (  # noqa: E402
    cargar_terreno_fx,
    cota_paraboloide,
    cota_plano,
    las_bytes,
    las_terreno_bytes,
    puntos_terreno,
)

MARCO = "FX-MARCO-1"
# FIXTURE de prueba (no de ingeniería): el IDW sesga el paraboloide; error relativo medido 4,4 % (sobre) y 2,3 % (bajo).
TOL_REL_VOLUMEN_FX = 0.10


def _p():
    return [
        {"nombre": "resolucion", "valor": 1.0, "unidad": "m", "fuente": "FIXTURE"},
        {"nombre": "metodo_interpolacion", "valor": "idw", "unidad": "adim", "fuente": "FIXTURE"},
        {"nombre": "radio_busqueda", "valor": 2.0, "unidad": "m", "fuente": "FIXTURE"},
    ]


@pytest.fixture(scope="module")
def fx():
    return cargar_terreno_fx()


def _mdt(tmp_path, nombre, datos):
    las = tmp_path / f"{nombre}.las"
    las.write_bytes(datos)
    return topo_mdt.ejecutar(
        las, tmp_path / nombre, marco_id=MARCO, es_fixture=True, parametros=_p()
    )["salida"]


def _las_desplazado(fx, forma, dz):
    pts = [(e, n, z + dz) for e, n, z in puntos_terreno(fx, forma)]
    return las_bytes(
        puntos=pts,
        desplazamiento=(fx["origen_e"]["valor"], fx["origen_n"]["valor"], 0.0),
        epsg=32719,
    )


def test_50_mm_inyectados_en_la_nube_se_ven_como_volumen_exacto(tmp_path, fx):
    a = _mdt(tmp_path, "a", las_terreno_bytes(fx, "plano", epsg=32719))
    b = _mdt(tmp_path, "b", _las_desplazado(fx, "plano", 0.05))
    r = topo_volumen.entre_mdt(b, MARCO, a, MARCO)
    assert r["estado"] == "CALCULADO" and r["celdas_evaluadas"] == 441
    assert r["neto_m3"] == pytest.approx(0.05 * 441, abs=1e-6)
    # Control: el mismo MDT contra sí mismo no tiene volumen.
    assert topo_volumen.entre_mdt(a, MARCO, a, MARCO)["neto_m3"] == 0.0


def test_marcos_distintos_entre_mdt_no_se_evaluan(tmp_path, fx):
    a = _mdt(tmp_path, "a", las_terreno_bytes(fx, "plano", epsg=32719))
    r = topo_volumen.entre_mdt(a, MARCO, a, "FX-MARCO-2")
    assert r["estado"] == "NO_EVALUADO" and r["motivo"] == "MARCOS_DISTINTOS" and "neto_m3" not in r


def test_paraboloide_contra_plano_sobre_y_bajo_cercanos_a_la_forma_cerrada(tmp_path, fx):
    """Se comparan `sobre` y `bajo` por separado: el neto es una resta de dos volúmenes grandes y casi iguales
    (mal condicionado: el IDW lo desvía ~40 % aunque cada parte esté a ~4 %), por eso no se usa como criterio."""
    a = _mdt(tmp_path, "p", las_terreno_bytes(fx, "paraboloide", epsg=32719))
    b = _mdt(tmp_path, "l", las_terreno_bytes(fx, "plano", epsg=32719))
    r = topo_volumen.entre_mdt(a, MARCO, b, MARCO)
    g = topo_mdt.leer_mdt(a)
    # Referencia independiente: forma cerrada evaluada en los centros de las mismas celdas.
    ny, nx = g["celdas"].shape
    xs = g["origen"][0] + (np.arange(nx) + 0.5) * g["ancho_celda_m"]
    ys = g["origen"][1] - (np.arange(ny) + 0.5) * g["alto_celda_m"]
    ex, en = np.meshgrid(xs, ys)
    dz = np.vectorize(lambda e, n: cota_paraboloide(fx, e, n) - cota_plano(fx, e, n))(ex, en)
    area = g["ancho_celda_m"] * g["alto_celda_m"]
    ref_sobre, ref_bajo = float(dz[dz > 0].sum()) * area, float(-dz[dz < 0].sum()) * area
    err_sobre = abs(r["volumen_sobre_m3"] - ref_sobre) / ref_sobre
    err_bajo = abs(r["volumen_bajo_m3"] - ref_bajo) / ref_bajo
    assert err_sobre <= TOL_REL_VOLUMEN_FX and err_bajo <= TOL_REL_VOLUMEN_FX
    # Control: la prueba discrimina; una tolerancia de 0,1 % no se cumpliría con este interpolador.
    assert max(err_sobre, err_bajo) > 1e-3
