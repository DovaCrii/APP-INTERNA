"""T8: lectores de cabecera LAS/LAZ/COPC y GeoTIFF portados de AeroConvert, con controles negativos."""

import hashlib
import json
import shutil
import subprocess

import pytest
from jej_topo import cabecera, las
from jej_topo.cabecera import ErrorCabecera

from .constructor import (
    DESPLAZAMIENTO_FX,
    ESCALA_FX,
    PUNTOS_FX,
    WKT_FX,
    copc_bytes,
    las_bytes,
    tiff_bytes,
)

XS, YS, ZS = zip(*PUNTOS_FX, strict=True)


def _escribir(tmp_path, nombre, datos):
    ruta = tmp_path / nombre
    ruta.write_bytes(datos)
    return ruta


# --- LAS ---


def test_las_1_2_cuenta_bounds_formato_y_sha(tmp_path):
    datos = las_bytes(version=(1, 2), formato=2, epsg=32719)
    r = cabecera.leer_cabecera(_escribir(tmp_path, "a.las", datos))
    assert (r["tipo"], r["formato"], r["version"], r["formato_punto"]) == (
        "NUBE_PUNTOS",
        "LAS",
        "1.2",
        2,
    )
    assert r["puntos"] == len(PUNTOS_FX) and r["comprimido"] is False
    assert r["bounds"]["min"] == [min(XS), min(YS), min(ZS)]
    assert r["bounds"]["max"] == [max(XS), max(YS), max(ZS)]
    assert r["bounds"]["unidades"] == "SIN_VERIFICAR"
    assert r["escala"] == list(ESCALA_FX) and r["desplazamiento"] == list(DESPLAZAMIENTO_FX)
    assert r["sha256"] == hashlib.sha256(datos).hexdigest()
    assert r["tamano_bytes"] == len(datos)


def test_crs_declarado_nunca_validado(tmp_path):
    r = cabecera.leer_cabecera(_escribir(tmp_path, "a.las", las_bytes(epsg=32719)))
    assert r["crs_declarado"] == {
        "epsg": 32719, "wkt": None, "estado": "POR_VERIFICAR", "fuente": "CABECERA_ARCHIVO",
    }  # fmt: skip
    # Sin CRS: no se inventa uno y queda PENDIENTE (nunca VALIDADO).
    s = cabecera.leer_cabecera(_escribir(tmp_path, "b.las", las_bytes(epsg=None)))
    assert s["crs_declarado"]["epsg"] is None and s["crs_declarado"]["estado"] == "PENDIENTE"


def test_las_1_4_toma_epsg_del_wkt_y_la_cuenta_de_64_bits(tmp_path):
    datos = las_bytes(version=(1, 4), formato=6, wkt=WKT_FX.format(epsg=32718), cuenta_declarada=5)
    r = cabecera.leer_cabecera(_escribir(tmp_path, "w.las", datos))
    assert r["version"] == "1.4" and r["puntos"] == 5
    assert r["crs_declarado"]["epsg"] == 32718 and r["crs_declarado"]["estado"] == "POR_VERIFICAR"
    assert "FIXTURE proyectado" in r["crs_declarado"]["wkt"]


def test_laz_y_copc_se_distinguen(tmp_path):
    laz = las_bytes(version=(1, 4), formato=6, comprimido=True, con_puntos=False)
    assert cabecera.leer_cabecera(_escribir(tmp_path, "a.laz", laz))["formato"] == "LAZ"
    r = cabecera.leer_cabecera(_escribir(tmp_path, "a.copc.laz", copc_bytes()))
    assert r["formato"] == "COPC" and r["comprimido"] is True and r["formato_punto"] == 7
    # Un VLR copc con formato de punto antiguo NO es COPC.
    falso = copc_bytes(formato=3)
    assert cabecera.leer_cabecera(_escribir(tmp_path, "f.laz", falso))["formato"] == "LAZ"


def test_el_orden_alternado_de_limites_se_lee_bien(tmp_path):
    r = cabecera.leer_cabecera(_escribir(tmp_path, "a.las", las_bytes()))
    assert r["bounds"]["min"] != r["bounds"]["max"]
    assert all(a <= b for a, b in zip(r["bounds"]["min"], r["bounds"]["max"], strict=True))


# --- LAS: negativos ---


def test_negativo_firma_invalida(tmp_path):
    with pytest.raises(ErrorCabecera, match="firma desconocida"):
        cabecera.leer_cabecera(_escribir(tmp_path, "x.las", b"XXXX" + bytes(300)))
    with pytest.raises(ErrorCabecera, match="LASF"):
        cabecera.cabecera_las(_escribir(tmp_path, "y.las", b"XXXX" + bytes(300)))


@pytest.mark.parametrize("corte", [3, 20, 100, 226])
def test_negativo_cabecera_truncada(tmp_path, corte):
    datos = las_bytes()[:corte]
    with pytest.raises((ErrorCabecera, ValueError)):
        cabecera.cabecera_las(_escribir(tmp_path, "t.las", datos))


def test_negativo_cabecera_14_truncada(tmp_path):
    datos = las_bytes(version=(1, 4), formato=6)[:300]
    with pytest.raises(ErrorCabecera, match="truncado"):
        cabecera.cabecera_las(_escribir(tmp_path, "t.las", datos))


def test_negativo_puntos_truncados(tmp_path):
    datos = las_bytes()
    with pytest.raises(ErrorCabecera, match="truncado"):
        cabecera.cabecera_las(_escribir(tmp_path, "t.las", datos[:-5]))
    # La cabecera declara más puntos que los que hay.
    with pytest.raises(ErrorCabecera, match="truncado"):
        cabecera.cabecera_las(_escribir(tmp_path, "m.las", las_bytes(cuenta_declarada=500)))


def test_negativo_limites_no_finitos(tmp_path):
    datos = bytearray(las_bytes())
    datos[179:187] = bytes.fromhex("000000000000f87f")  # NaN en max_x
    with pytest.raises(ErrorCabecera, match="no finitos"):
        cabecera.cabecera_las(_escribir(tmp_path, "n.las", bytes(datos)))


def test_negativo_vlr_declarados_de_mas_no_cuelgan(tmp_path):
    datos = bytearray(las_bytes())
    datos[100:104] = (40000).to_bytes(4, "little")  # un archivo hostil declara 40000 VLR
    r = cabecera.cabecera_las(_escribir(tmp_path, "h.las", bytes(datos)))
    assert r["vlrs"] <= 256


# --- WKT ---


@pytest.mark.parametrize(
    "wkt,esperado",
    [
        (WKT_FX.format(epsg=32719), 32719),
        ('COMPD_CS["c",' + WKT_FX.format(epsg=32719) + ',VERT_CS["v",UNIT["metre",1,AUTHORITY["EPSG","9001"]]]]', 32719),
        ('GEOGCRS["g",ID["EPSG",4326]]', 4326),
        ('PROJCS["sin autoridad"]', None),
        ("", None),
        ("basura[[[", None),
    ],
)  # fmt: skip
def test_epsg_de_wkt(wkt, esperado):
    assert las._epsg_de_wkt(wkt) == esperado


# --- GeoTIFF ---


@pytest.mark.parametrize("big", [False, True])
@pytest.mark.parametrize("little", [True, False])
def test_geotiff_clasico_y_bigtiff(tmp_path, big, little):
    r = cabecera.leer_cabecera(
        _escribir(tmp_path, "r.tif", tiff_bytes(big=big, little=little, epsg=32719))
    )
    assert r["tipo"] == "RASTER" and r["formato"] == ("BIGTIFF" if big else "GEOTIFF")
    assert (r["ancho_px"], r["alto_px"]) == (40, 30)
    # origen (5000, 6000), 40 px y 30 px a 0,5 por píxel
    assert r["bounds"]["min"] == [5000.0, 6000.0 - 30 * 0.5]
    assert r["bounds"]["max"] == [5000.0 + 40 * 0.5, 6000.0]
    assert r["crs_declarado"]["epsg"] == 32719 and r["crs_declarado"]["estado"] == "POR_VERIFICAR"


def test_geotiff_atadura_fuera_del_pixel_cero_se_lleva_a_la_esquina(tmp_path):
    datos = tiff_bytes(atadura=(10, 4, 0, 5000.0, 6000.0, 0.0))
    r = cabecera.leer_cabecera(_escribir(tmp_path, "r.tif", datos))
    assert r["bounds"]["max"][1] == 6000.0 + 4 * 0.5  # la esquina superior queda 4 px más arriba
    assert r["bounds"]["min"][0] == 5000.0 - 10 * 0.5


def test_geotiff_sin_georreferencia_ni_crs(tmp_path):
    r = cabecera.leer_cabecera(_escribir(tmp_path, "s.tif", tiff_bytes(escala=None, atadura=None)))
    assert r["bounds"] is None and r["crs_declarado"]["estado"] == "PENDIENTE"
    assert any("sin georreferencia" in a for a in r["advertencias"])


def test_geotiff_teselado_sin_reducciones_no_es_candidato_cog(tmp_path):
    r = cabecera.leer_cabecera(_escribir(tmp_path, "c.tif", tiff_bytes(teselado=True)))
    assert r["teselado"] is True and r["candidato_cog"] is False


@pytest.mark.parametrize(
    "datos", [b"", b"II", b"II*\x00", tiff_bytes()[:30], b"II\x2a\x00\xff\xff\xff\x7f" + bytes(8)]
)
def test_negativo_tiff_truncado_o_incoherente(tmp_path, datos):
    with pytest.raises(ErrorCabecera):
        cabecera.cabecera_geotiff(_escribir(tmp_path, "t.tif", datos))


def test_negativo_tiff_bigtiff_con_offsets_no_8(tmp_path):
    datos = bytearray(tiff_bytes(big=True))
    datos[4:6] = (4).to_bytes(2, "little")
    with pytest.raises(ErrorCabecera, match="no soportado"):
        cabecera.cabecera_geotiff(_escribir(tmp_path, "b.tif", bytes(datos)))


def test_negativo_firma_desconocida_en_el_despachador(tmp_path):
    with pytest.raises(ErrorCabecera):
        cabecera.leer_cabecera(_escribir(tmp_path, "z.bin", b"PK\x03\x04" + bytes(100)))


def test_no_se_modifica_el_archivo_leido(tmp_path):
    ruta = _escribir(tmp_path, "a.las", las_bytes())
    antes = ruta.read_bytes()
    cabecera.leer_cabecera(ruta)
    assert ruta.read_bytes() == antes


# --- oráculo opcional: pdal info ---


@pytest.mark.skipif(
    shutil.which("pdal") is None, reason="pdal no está instalado (oráculo opcional)"
)
def test_oraculo_pdal_info_coincide_en_cuenta_y_limites(tmp_path):
    ruta = _escribir(tmp_path, "o.las", las_bytes(version=(1, 2), formato=2))
    salida = subprocess.run(
        ["pdal", "info", "--summary", str(ruta)], capture_output=True, text=True, check=True
    )
    resumen = json.loads(salida.stdout)["summary"]
    r = cabecera.leer_cabecera(ruta)
    assert resumen["num_points"] == r["puntos"]
    assert resumen["bounds"]["minx"] == pytest.approx(r["bounds"]["min"][0], abs=1e-6)
    assert resumen["bounds"]["maxz"] == pytest.approx(r["bounds"]["max"][2], abs=1e-6)


def test_jej_topo_es_python_puro_y_no_importa_otros_paquetes_jej():
    import ast
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[2] / "jej_topo"
    importados = set()
    for a in raiz.rglob("*.py"):
        for n in ast.walk(ast.parse(a.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Import):
                importados |= {x.name.split(".")[0] for x in n.names}
            elif isinstance(n, ast.ImportFrom) and not n.level and n.module:
                importados.add(n.module.split(".")[0])
    assert importados.isdisjoint(
        {"django", "jej_kernel", "jej_hidraulica", "jej_paquete", "pyproj", "osgeo"}
    )
