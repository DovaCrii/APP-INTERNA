"""Job `topo_mdt` (T6, ADR 0034): LAS/LAZ/COPC -> MDT en COG con PDAL (`writers.gdal`) y GDAL (driver COG).

Todos los parámetros se declaran con fuente o FIXTURE; no hay valores por omisión. `nodata` es un centinela
técnico (no un valor de ingeniería) y queda en la salida. El MDT hereda la georreferencia que trae el archivo
(no se reproyecta). La interpolación es la elegida por quien invoca: este job no afirma exactitud.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from jej_topo import cabecera

from jej_worker import topo_comun

TIPO = "MDT_COG"
NODATA = -9999.0  # centinela técnico de celda sin dato, no un valor de ingeniería
METODOS = ("idw", "mean", "min", "max")
REQUERIDOS = {
    "resolucion": (int, float),
    "metodo_interpolacion": str,
    "radio_busqueda": (int, float),
}
EXTENSIONES_ENTRADA = {".las", ".laz"}


class EntradaInvalida(ValueError):
    """El origen no es una nube legible o un valor de parámetro no tiene sentido físico."""


def _positivo(p: dict, nombre: str) -> float:
    v = float(p[nombre])
    if not v > 0:
        raise topo_comun.ParametroInvalido(f"{nombre}: debe ser > 0")
    return v


def ejecutar(
    origen: Path | str,
    destino_dir: Path | str,
    *,
    marco_id: str,
    es_fixture: bool,
    parametros: list[dict],
) -> dict:
    """Devuelve `{"derivado", "salida", "verificacion"}`. `parametros`: resolucion, metodo_interpolacion, radio_busqueda."""
    import pdal
    from osgeo import gdal

    gdal.UseExceptions()
    origen, destino_dir = Path(origen), Path(destino_dir)
    declarados = topo_comun.validar_parametros(parametros, REQUERIDOS, es_fixture)
    p = {d["nombre"]: d["valor"] for d in declarados}
    resolucion, radio = _positivo(p, "resolucion"), _positivo(p, "radio_busqueda")
    if p["metodo_interpolacion"] not in METODOS:
        raise topo_comun.ParametroInvalido(f"metodo_interpolacion: debe ser uno de {METODOS}")
    if origen.suffix.lower() not in EXTENSIONES_ENTRADA:
        raise EntradaInvalida(f"extensión no admitida: {origen.suffix}")
    try:
        h = cabecera.leer_cabecera(origen)
    except cabecera.ErrorCabecera as e:
        raise EntradaInvalida(str(e)) from e
    if h["tipo"] != "NUBE_PUNTOS":
        raise EntradaInvalida("el origen no es una nube de puntos")
    destino_dir.mkdir(parents=True, exist_ok=True)
    salida = destino_dir / (origen.stem + ".mdt.tif")
    lector = "readers.copc" if h["formato"] == "COPC" else "readers.las"
    with tempfile.TemporaryDirectory() as tmp:
        crudo = Path(tmp) / "crudo.tif"
        pdal.Pipeline(
            json.dumps(
                [
                    {"type": lector, "filename": str(origen)},
                    {
                        "type": "writers.gdal",
                        "filename": str(crudo),
                        "resolution": resolucion,
                        "radius": radio,
                        "output_type": p["metodo_interpolacion"],
                        "nodata": NODATA,
                        "gdalopts": "COMPRESS=NONE",
                    },
                ]
            )
        ).execute()
        salida.unlink(missing_ok=True)
        gdal.Translate(str(salida), str(crudo), format="COG")
    ds = gdal.Open(str(salida))
    banda = ds.GetRasterBand(1)
    celdas = banda.ReadAsArray()
    verificacion = {
        "layout": ds.GetMetadata("IMAGE_STRUCTURE").get("LAYOUT"),
        "tamano": [ds.RasterXSize, ds.RasterYSize],
        "geotransform": list(ds.GetGeoTransform()),
        "nodata": banda.GetNoDataValue(),
        "celdas_sin_dato": int((celdas == banda.GetNoDataValue()).sum()),
        "tiene_crs": bool(ds.GetProjection()),
    }
    ds = None
    derivado = topo_comun.construir_derivado(
        tipo=TIPO,
        origen=origen,
        marco_id=marco_id,
        es_fixture=es_fixture,
        herramienta={
            "nombre": "PDAL writers.gdal + GDAL COG",
            "version": f"PDAL {pdal.info.version}; GDAL {gdal.__version__}",
        },
        parametros=declarados,
        salida=salida,
        formato="COG",
        sha_origen=h["sha256"],
    )
    return {"derivado": derivado, "salida": salida, "verificacion": verificacion}


def leer_mdt(ruta: Path | str) -> dict:
    """Lee un MDT (COG/GeoTIFF norte-arriba) a matriz y geometría de grilla para el kernel de volúmenes.

    El tamaño de celda va en unidades del CRS del archivo; que sean metros NO se verifica (C-15 abierta).
    """
    from osgeo import gdal

    gdal.UseExceptions()
    ds = gdal.Open(str(ruta))
    gt = ds.GetGeoTransform()
    if gt[2] != 0 or gt[4] != 0 or gt[5] >= 0 or gt[1] <= 0:
        raise EntradaInvalida("el MDT no es una grilla norte-arriba sin rotación")
    banda = ds.GetRasterBand(1)
    return {
        "celdas": banda.ReadAsArray(),
        "ancho_celda_m": gt[1],
        "alto_celda_m": -gt[5],
        "origen": (gt[0], gt[3]),
        "nodata": banda.GetNoDataValue(),
    }
