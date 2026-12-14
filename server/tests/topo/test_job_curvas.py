"""T8 (ADR 0034): job topo_curvas (MDT -> GeoJSON + DXF BORRADOR). Necesita PDAL y GDAL (entorno `geo`)."""

import json
import math

import ezdxf
import pytest

pytest.importorskip("pdal")
pytest.importorskip("osgeo.gdal")
from jej_kernel import contratos  # noqa: E402
from jej_worker import topo_comun, topo_curvas, topo_mdt  # noqa: E402

from .constructor import cargar_terreno_fx, cota_plano, las_terreno_bytes  # noqa: E402

MARCO = "FX-MARCO-1"
# FIXTURE de prueba (no de ingeniería): desvío vertical admitido entre la curva y el plano exacto; se fijó
# sobre el error medido del MDT por IDW (0,041 m en el plano).
TOL_COTA_FX = 0.05


def _p(eq=0.5, base=0.0, fuente="FIXTURE"):
    return [
        {"nombre": "equidistancia", "valor": eq, "unidad": "m", "fuente": fuente},
        {"nombre": "cota_base", "valor": base, "unidad": "m", "fuente": fuente},
    ]


@pytest.fixture(scope="module")
def fx():
    return cargar_terreno_fx()


@pytest.fixture(scope="module")
def mdt_plano(tmp_path_factory, fx):
    d = tmp_path_factory.mktemp("mdt")
    las = d / "plano.las"
    las.write_bytes(las_terreno_bytes(fx, "plano", epsg=32719))
    pm = [
        {"nombre": "resolucion", "valor": 1.0, "unidad": "m", "fuente": "FIXTURE"},
        {"nombre": "metodo_interpolacion", "valor": "idw", "unidad": "adim", "fuente": "FIXTURE"},
        {"nombre": "radio_busqueda", "valor": 2.0, "unidad": "m", "fuente": "FIXTURE"},
    ]
    return topo_mdt.ejecutar(las, d / "o", marco_id=MARCO, es_fixture=True, parametros=pm)["salida"]


def _curvas(mdt, tmp_path, **kw):
    return topo_curvas.ejecutar(
        mdt, tmp_path / "c", marco_id=MARCO, es_fixture=True, parametros=_p(**kw)
    )


def test_curvas_en_niveles_multiplos_de_la_equidistancia_y_sobre_el_plano(tmp_path, mdt_plano, fx):
    r = _curvas(mdt_plano, tmp_path)
    fc = json.loads(r["salida_geojson"].read_text(encoding="utf-8"))
    assert r["verificacion"]["curvas"] == len(fc["features"]) >= 2
    for cota in r["verificacion"]["cotas"]:
        k = cota / 0.5
        assert math.isclose(k, round(k), abs_tol=1e-9)  # nivel = base + k·equidistancia
    desvio = 0.0
    for f in fc["features"]:
        for e, n, *_ in f["geometry"]["coordinates"]:
            desvio = max(desvio, abs(cota_plano(fx, e, n) - f["properties"]["cota"]))
    assert desvio <= TOL_COTA_FX


def test_niveles_son_exactamente_los_del_rango_del_mdt(tmp_path, mdt_plano):
    gd = topo_mdt.leer_mdt(mdt_plano)["celdas"]
    zmin, zmax = float(gd.min()), float(gd.max())
    esperados = [k * 0.5 for k in range(math.floor(zmin / 0.5) + 1, math.ceil(zmax / 0.5))]
    assert _curvas(mdt_plano, tmp_path)["verificacion"]["cotas"] == pytest.approx(esperados)


def test_doble_equidistancia_da_la_mitad_de_niveles_y_la_base_los_desplaza(tmp_path, mdt_plano):
    a = _curvas(mdt_plano, tmp_path)["verificacion"]["cotas"]
    b = _curvas(mdt_plano, tmp_path / "b", eq=1.0)["verificacion"]["cotas"]
    assert all(math.isclose(c % 1.0, 0.0, abs_tol=1e-9) for c in b)
    assert abs(len(b) - len(a) / 2) <= 1
    c = _curvas(mdt_plano, tmp_path / "c", base=0.25)["verificacion"]["cotas"]
    assert all(math.isclose((x - 0.25) % 0.5, 0.0, abs_tol=1e-9) for x in c)
    assert not any(
        math.isclose(x % 0.5, 0.0, abs_tol=1e-9) for x in c
    )  # control: ya no coinciden con la base 0


def test_dxf_borrador_misma_cuenta_cota_z_y_marca(tmp_path, mdt_plano):
    r = _curvas(mdt_plano, tmp_path)
    doc = ezdxf.readfile(r["salida_dxf"])
    assert doc.header["$INSUNITS"] == 6 and "BORRADOR" in doc.header["$PROJECTNAME"]
    pls = list(doc.modelspace().query("POLYLINE"))
    assert len(pls) == r["verificacion"]["curvas"] == r["verificacion"]["curvas_dxf"]
    assert {p.dxf.layer for p in pls} == {
        topo_curvas.CAPA_DXF
    } and "BORRADOR" in topo_curvas.CAPA_DXF
    fc = json.loads(r["salida_geojson"].read_text(encoding="utf-8"))
    for pl, f in zip(pls, fc["features"], strict=True):
        z = f["properties"]["cota"]
        assert all(math.isclose(v.dxf.location.z, z, abs_tol=1e-9) for v in pl.vertices)
        assert len(pl.vertices) == len(f["geometry"]["coordinates"])


def test_dos_derivados_validos_derivados_con_sha_del_mdt_y_borrador_en_el_dxf(tmp_path, mdt_plano):
    r = _curvas(mdt_plano, tmp_path)
    for clave, formato in (
        ("derivado_geojson", "GeoJSON"),
        ("derivado_dxf", "DXF R2018 (BORRADOR)"),
    ):
        d = r[clave]
        assert contratos.errores("topo-derivative-1", d) == []
        assert d["tipo"] == "CURVAS" and d["estado"] == "DERIVADO" and d["marco_id"] == MARCO
        assert d["origen"]["sha256"] == topo_comun.sha256_archivo(mdt_plano)
        assert d["salida"]["formato"] == formato
    assert any("BORRADOR" in t for t in r["derivado_dxf"]["que_no_demuestra"])
    assert not any("BORRADOR" in t for t in r["derivado_geojson"]["que_no_demuestra"])
    assert r["derivado_dxf"]["salida"]["sha256"] != r["derivado_geojson"]["salida"]["sha256"]


def test_misma_entrada_mismo_geojson(tmp_path, mdt_plano):
    a = _curvas(mdt_plano, tmp_path / "1")["derivado_geojson"]["salida"]["sha256"]
    b = _curvas(mdt_plano, tmp_path / "2")["derivado_geojson"]["salida"]["sha256"]
    assert a == b


@pytest.mark.parametrize("faltante", ["equidistancia", "cota_base"])
def test_parametro_ausente_se_rechaza_no_hay_valor_por_omision(tmp_path, mdt_plano, faltante):
    ps = [x for x in _p() if x["nombre"] != faltante]
    with pytest.raises(topo_comun.ParametroInvalido):
        topo_curvas.ejecutar(
            mdt_plano, tmp_path / "o", marco_id=MARCO, es_fixture=True, parametros=ps
        )
    assert not (tmp_path / "o").exists()


def test_parametro_sin_fuente_y_fixture_en_derivado_real_se_rechazan(tmp_path, mdt_plano):
    sin = _p()
    sin[0]["fuente"] = " "
    with pytest.raises(topo_comun.ParametroInvalido, match="sin fuente"):
        topo_curvas.ejecutar(mdt_plano, tmp_path, marco_id=MARCO, es_fixture=True, parametros=sin)
    with pytest.raises(topo_comun.ParametroInvalido, match="real"):
        topo_curvas.ejecutar(mdt_plano, tmp_path, marco_id=MARCO, es_fixture=False, parametros=_p())
    r = topo_curvas.ejecutar(
        mdt_plano,
        tmp_path / "ok",
        marco_id=MARCO,
        es_fixture=False,
        parametros=_p(fuente="Especificación de prueba EP-1, tabla 3"),
    )
    assert r["derivado_geojson"]["es_fixture"] is False


@pytest.mark.parametrize("eq", [0.0, -0.5])
def test_equidistancia_no_positiva_se_rechaza(tmp_path, mdt_plano, eq):
    with pytest.raises(topo_comun.ParametroInvalido):
        _curvas(mdt_plano, tmp_path, eq=eq)


def test_origen_no_raster_se_rechaza(tmp_path, fx):
    las = tmp_path / "n.las"
    las.write_bytes(las_terreno_bytes(fx, "plano"))
    with pytest.raises(topo_curvas.EntradaInvalida):
        _curvas(las, tmp_path)
