"""Job `topo_curvas` (T8, ADR 0034): curvas de nivel desde un MDT (COG/GeoTIFF) con GDAL -> GeoJSON + DXF BORRADOR.

- Coordenadas en el CRS del MDT, sin transformar (el cliente nunca transforma CRS; no se valida EPSG ni datum).
- Parámetros `equidistancia` y `cota_base` declarados siempre con fuente o FIXTURE; sin valores por omisión.
- El DXF es BORRADOR – NO OFICIAL (ADR 0017): R2018, `$INSUNITS=6` (convención E2 del ADR 0016; que el CRS esté
  en metros NO se verifica), una polilínea 3D por curva en la capa `TOPO_CURVAS_BORRADOR` (z = cota). No es lámina.
- Por contrato (una sola `salida` por derivado) el job entrega DOS derivados CURVAS: GeoJSON y DXF.
"""

from __future__ import annotations

import json
from pathlib import Path

import ezdxf
from jej_topo import cabecera

from jej_worker import topo_comun

TIPO = "CURVAS"
CAPA_DXF = "TOPO_CURVAS_BORRADOR"
MARCA_BORRADOR = "BORRADOR - NO OFICIAL"
REQUERIDOS = {"equidistancia": (int, float), "cota_base": (int, float)}
CAMPO_COTA = "cota"
NO_DEMUESTRA_DXF = (
    "BORRADOR – NO OFICIAL: no es una lámina oficial (ADR 0017).",
    "Las unidades del CRS del MDT no están verificadas (C-15): $INSUNITS=6 sigue la convención E2, no es una validación.",
)


class EntradaInvalida(ValueError):
    """El origen no es un ráster de MDT legible."""


def _escribir_dxf(features: list[dict], destino: Path) -> int:
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 6
    doc.header["$PROJECTNAME"] = MARCA_BORRADOR
    doc.layers.add(CAPA_DXF)
    msp = doc.modelspace()
    for f in features:
        z = f["properties"][CAMPO_COTA]
        pts = [(x, y, z) for x, y, *_ in f["geometry"]["coordinates"]]
        msp.add_polyline3d(pts, dxfattribs={"layer": CAPA_DXF})
    doc.saveas(destino)
    return len(features)


def ejecutar(
    mdt: Path | str,
    destino_dir: Path | str,
    *,
    marco_id: str,
    es_fixture: bool,
    parametros: list[dict],
) -> dict:
    """Devuelve `{"derivado_geojson", "derivado_dxf", "salida_geojson", "salida_dxf", "verificacion"}`."""
    from osgeo import gdal, ogr

    gdal.UseExceptions()
    ogr.UseExceptions()
    mdt, destino_dir = Path(mdt), Path(destino_dir)
    declarados = topo_comun.validar_parametros(parametros, REQUERIDOS, es_fixture)
    p = {d["nombre"]: d["valor"] for d in declarados}
    if not float(p["equidistancia"]) > 0:
        raise topo_comun.ParametroInvalido("equidistancia: debe ser > 0")
    try:
        h = cabecera.leer_cabecera(mdt)
    except cabecera.ErrorCabecera as e:
        raise EntradaInvalida(str(e)) from e
    if h["tipo"] != "RASTER":
        raise EntradaInvalida("el origen no es un ráster")
    destino_dir.mkdir(parents=True, exist_ok=True)
    geojson = destino_dir / (mdt.stem + ".curvas.geojson")
    dxf = destino_dir / (mdt.stem + ".curvas.borrador.dxf")
    geojson.unlink(missing_ok=True)
    ds = gdal.Open(str(mdt))
    banda = ds.GetRasterBand(1)
    nodata = banda.GetNoDataValue()
    salida = gdal.GetDriverByName("GeoJSON").Create(
        str(geojson), 0, 0, 0, gdal.GDT_Unknown, ["RFC7946=NO"]
    )
    capa = salida.CreateLayer(
        "curvas", srs=ds.GetSpatialRef(), geom_type=ogr.wkbLineString, options=["RFC7946=NO"]
    )
    capa.CreateField(ogr.FieldDefn("id", ogr.OFTInteger))
    capa.CreateField(ogr.FieldDefn(CAMPO_COTA, ogr.OFTReal))
    opciones = [
        f"LEVEL_INTERVAL={float(p['equidistancia'])!r}",
        f"LEVEL_BASE={float(p['cota_base'])!r}",
        "ID_FIELD=0",
        "ELEV_FIELD=1",
    ]
    if nodata is not None:
        opciones.append(f"NODATA={nodata!r}")
    gdal.ContourGenerateEx(banda, capa, options=opciones)
    salida.FlushCache()
    salida = capa = ds = None
    fc = json.loads(geojson.read_text(encoding="utf-8"))
    features = [f for f in fc["features"] if len(f["geometry"]["coordinates"]) >= 2]
    n_dxf = _escribir_dxf(features, dxf)
    herramienta = {"nombre": "GDAL ContourGenerateEx", "version": f"GDAL {gdal.__version__}"}
    comun = {
        "tipo": TIPO,
        "origen": mdt,
        "marco_id": marco_id,
        "es_fixture": es_fixture,
        "herramienta": herramienta,
        "parametros": declarados,
        "sha_origen": h["sha256"],
    }
    d_geo = topo_comun.construir_derivado(**comun, salida=geojson, formato="GeoJSON")
    d_dxf = topo_comun.construir_derivado(
        **comun,
        salida=dxf,
        formato="DXF R2018 (BORRADOR)",
        que_no_demuestra=(*topo_comun.QUE_NO_DEMUESTRA, *NO_DEMUESTRA_DXF),
    )
    return {
        "derivado_geojson": d_geo,
        "derivado_dxf": d_dxf,
        "salida_geojson": geojson,
        "salida_dxf": dxf,
        "verificacion": {
            "curvas": len(features),
            "curvas_dxf": n_dxf,
            "cotas": sorted({f["properties"][CAMPO_COTA] for f in features}),
        },
    }
