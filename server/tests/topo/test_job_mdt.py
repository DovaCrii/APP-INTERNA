"""T6 (ADR 0034): job topo_mdt (LAS -> MDT en COG). Necesita PDAL y GDAL: se omite fuera del entorno `geo`."""

import numpy as np
import pytest

pytest.importorskip("pdal")
pytest.importorskip("osgeo.gdal")
from jej_kernel import contratos  # noqa: E402
from jej_worker import topo_comun, topo_copc, topo_mdt  # noqa: E402
from osgeo import gdal  # noqa: E402

from .constructor import (  # noqa: E402
    cargar_terreno_fx,
    cota_paraboloide,
    cota_plano,
    las_bytes,
    las_terreno_bytes,
    puntos_terreno,
)

gdal.UseExceptions()
MARCO = "FX-MARCO-1"
# Tolerancias de PRUEBA, FIXTURE (no son de ingeniería ni de norma): fijadas sobre el error medido del
# terreno sintético con IDW (plano: 0,041 m; paraboloide: 0,199 m en los bordes de la nube).
TOL_PLANO_FX = 0.05
TOL_PARABOLOIDE_FX = 0.25
TOL_DESPLAZAMIENTO_FX = (
    1e-6  # el IDW es una media ponderada: un desplazamiento vertical se conserva exacto
)


def _p(**kw):
    base = {"resolucion": 1.0, "metodo_interpolacion": "idw", "radio_busqueda": 2.0}
    base.update(kw)
    unidades = {"resolucion": "m", "metodo_interpolacion": "adim", "radio_busqueda": "m"}
    return [
        {"nombre": k, "valor": v, "unidad": unidades[k], "fuente": "FIXTURE"}
        for k, v in base.items()
    ]


@pytest.fixture(scope="module")
def fx():
    return cargar_terreno_fx()


def _las(tmp_path, fx, forma, nombre="t.las"):
    ruta = tmp_path / nombre
    ruta.write_bytes(las_terreno_bytes(fx, forma, epsg=32719))
    return ruta


def _raster(ruta):
    ds = gdal.Open(str(ruta))
    b = ds.GetRasterBand(1)
    a, gt, nd = b.ReadAsArray(), ds.GetGeoTransform(), b.GetNoDataValue()
    return a, gt, nd


def _error(ruta, fx, cota):
    a, gt, nd = _raster(ruta)
    jj, ii = np.nonzero(a != nd)
    e, n = gt[0] + (ii + 0.5) * gt[1], gt[3] + (jj + 0.5) * gt[5]
    esperado = np.array([cota(fx, x, y) for x, y in zip(e, n, strict=True)])
    return a[a != nd] - esperado


@pytest.mark.parametrize(
    ("forma", "cota", "tol"),
    [("plano", cota_plano, TOL_PLANO_FX), ("paraboloide", cota_paraboloide, TOL_PARABOLOIDE_FX)],
)
def test_mdt_cog_cercano_a_la_forma_cerrada(tmp_path, fx, forma, cota, tol):
    r = topo_mdt.ejecutar(
        _las(tmp_path, fx, forma),
        tmp_path / "out",
        marco_id=MARCO,
        es_fixture=True,
        parametros=_p(),
    )
    v = r["verificacion"]
    assert v["layout"] == "COG" and v["tamano"] == [21, 21] and v["celdas_sin_dato"] == 0
    assert v["tiene_crs"] and v["nodata"] == topo_mdt.NODATA
    err = _error(r["salida"], fx, cota)
    assert err.size == 441 and float(np.abs(err).max()) <= tol


def test_control_negativo_una_tolerancia_demasiado_estricta_se_incumple(tmp_path, fx):
    """El paraboloide NO cumple la tolerancia del plano: la comparación discrimina, no aprueba todo."""
    r = topo_mdt.ejecutar(
        _las(tmp_path, fx, "paraboloide"),
        tmp_path / "out",
        marco_id=MARCO,
        es_fixture=True,
        parametros=_p(),
    )
    assert float(np.abs(_error(r["salida"], fx, cota_paraboloide)).max()) > TOL_PLANO_FX


def test_derivado_valido_con_sha_de_origen_y_parametros_declarados(tmp_path, fx):
    origen = _las(tmp_path, fx, "plano")
    r = topo_mdt.ejecutar(
        origen, tmp_path / "out", marco_id=MARCO, es_fixture=True, parametros=_p()
    )
    d = r["derivado"]
    assert contratos.errores("topo-derivative-1", d) == []
    assert d["tipo"] == "MDT_COG" and d["estado"] == "DERIVADO" and d["marco_id"] == MARCO
    assert d["origen"]["sha256"] == topo_comun.sha256_archivo(origen)
    assert d["salida"]["sha256"] == topo_comun.sha256_archivo(r["salida"])
    assert [x["nombre"] for x in d["parametros"]] == [
        "resolucion",
        "metodo_interpolacion",
        "radio_busqueda",
    ]
    assert all(x["fuente"] == "FIXTURE" for x in d["parametros"])


def test_inyectar_50_mm_en_la_nube_desplaza_el_mdt_50_mm(tmp_path, fx):
    base = tmp_path / "base.las"
    base.write_bytes(las_terreno_bytes(fx, "plano", epsg=32719))
    alta = tmp_path / "alta.las"
    pts = [(e, n, z + 0.05) for e, n, z in puntos_terreno(fx, "plano")]
    alta.write_bytes(
        las_bytes(
            puntos=pts,
            desplazamiento=(fx["origen_e"]["valor"], fx["origen_n"]["valor"], 0.0),
            epsg=32719,
        )
    )
    a = topo_mdt.ejecutar(base, tmp_path / "a", marco_id=MARCO, es_fixture=True, parametros=_p())
    b = topo_mdt.ejecutar(alta, tmp_path / "b", marco_id=MARCO, es_fixture=True, parametros=_p())
    da, db = _raster(a["salida"])[0], _raster(b["salida"])[0]
    assert float(np.abs((db - da) - 0.05).max()) <= TOL_DESPLAZAMIENTO_FX
    # Control: sin inyección, dos corridas del mismo origen dan diferencia nula.
    c = topo_mdt.ejecutar(base, tmp_path / "c", marco_id=MARCO, es_fixture=True, parametros=_p())
    assert float(np.abs(_raster(c["salida"])[0] - da).max()) == 0.0


def test_desde_copc_da_el_mismo_mdt_que_desde_las(tmp_path, fx):
    las = _las(tmp_path, fx, "paraboloide")
    copc = topo_copc.ejecutar(las, tmp_path / "c", marco_id=MARCO, es_fixture=True)["salida"]
    a = topo_mdt.ejecutar(las, tmp_path / "a", marco_id=MARCO, es_fixture=True, parametros=_p())
    # El job solo admite .las/.laz: un .copc.laz es .laz y se lee con readers.copc.
    b = topo_mdt.ejecutar(copc, tmp_path / "b", marco_id=MARCO, es_fixture=True, parametros=_p())
    assert float(np.abs(_raster(a["salida"])[0] - _raster(b["salida"])[0]).max()) <= 1e-9


def _quitar(params, nombre):
    return [x for x in params if x["nombre"] != nombre]


@pytest.mark.parametrize("faltante", ["resolucion", "metodo_interpolacion", "radio_busqueda"])
def test_parametro_ausente_se_rechaza_no_hay_valor_por_omision(tmp_path, fx, faltante):
    with pytest.raises(topo_comun.ParametroInvalido):
        topo_mdt.ejecutar(
            _las(tmp_path, fx, "plano"),
            tmp_path / "o",
            marco_id=MARCO,
            es_fixture=True,
            parametros=_quitar(_p(), faltante),
        )
    assert not (tmp_path / "o").exists()


def test_parametro_sin_fuente_se_rechaza(tmp_path, fx):
    ps = _p()
    ps[0]["fuente"] = ""
    with pytest.raises(topo_comun.ParametroInvalido, match="sin fuente"):
        topo_mdt.ejecutar(
            _las(tmp_path, fx, "plano"),
            tmp_path / "o",
            marco_id=MARCO,
            es_fixture=True,
            parametros=ps,
        )


def test_rotulo_fixture_en_derivado_real_se_rechaza_y_con_fuente_citada_se_acepta(tmp_path, fx):
    origen = _las(tmp_path, fx, "plano")
    with pytest.raises(topo_comun.ParametroInvalido, match="real"):
        topo_mdt.ejecutar(origen, tmp_path / "o", marco_id=MARCO, es_fixture=False, parametros=_p())
    citados = [dict(x, fuente="Especificación de prueba EP-1, tabla 2") for x in _p()]
    r = topo_mdt.ejecutar(
        origen, tmp_path / "o2", marco_id=MARCO, es_fixture=False, parametros=citados
    )
    assert r["derivado"]["es_fixture"] is False
    assert contratos.errores("topo-derivative-1", r["derivado"]) == []


@pytest.mark.parametrize(
    "malo",
    [
        {"resolucion": 0.0},
        {"resolucion": -1.0},
        {"radio_busqueda": 0.0},
        {"metodo_interpolacion": "kriging"},
    ],
)
def test_valores_sin_sentido_se_rechazan(tmp_path, fx, malo):
    with pytest.raises(topo_comun.ParametroInvalido):
        topo_mdt.ejecutar(
            _las(tmp_path, fx, "plano"),
            tmp_path / "o",
            marco_id=MARCO,
            es_fixture=True,
            parametros=_p(**malo),
        )


def test_origen_no_nube_se_rechaza(tmp_path):
    ruta = tmp_path / "x.las"
    ruta.write_bytes(b"basura" * 50)
    with pytest.raises(topo_mdt.EntradaInvalida):
        topo_mdt.ejecutar(ruta, tmp_path / "o", marco_id=MARCO, es_fixture=True, parametros=_p())
