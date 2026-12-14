"""Cabeceras de LAS/LAZ/COPC y GeoTIFF/COG (solo cabecera, nunca puntos ni píxeles).

Los lectores de bajo nivel están portados de AeroConvert (`las.py`, `tiff.py`, ver docs/PROCEDENCIA.md).
Esta capa los normaliza a un diccionario JSON con SHA-256 y reglas propias de la plataforma:

- El CRS que trae el archivo es DECLARADO y queda en `POR_VERIFICAR` (o `PENDIENTE` si no trae ninguno):
  nunca se valida ni se infiere EPSG, datum ni zona (C-15 abierta).
- Las coordenadas de `bounds` van en las unidades del CRS declarado, sin verificar (no se asumen metros).
- Un archivo que no empieza con la firma esperada, o que está truncado, se rechaza con `ErrorCabecera`.
"""

from __future__ import annotations

import hashlib
import math
import struct
from pathlib import Path

from jej_topo import las, tiff

BLOQUE_SHA = 1024 * 1024
ESTADO_CRS_DECLARADO = "POR_VERIFICAR"
ESTADO_CRS_AUSENTE = "PENDIENTE"
UNIDADES_SIN_VERIFICAR = "SIN_VERIFICAR"


class ErrorCabecera(ValueError):
    """Firma inválida, archivo truncado o cabecera incoherente."""


def sha256_archivo(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(BLOQUE_SHA), b""):
            h.update(bloque)
    return h.hexdigest()


def _crs(epsg: int | None, wkt: str = "") -> dict:
    declarado = epsg is not None or bool(wkt)
    return {
        "epsg": epsg,
        "wkt": wkt or None,
        "estado": ESTADO_CRS_DECLARADO if declarado else ESTADO_CRS_AUSENTE,
        "fuente": "CABECERA_ARCHIVO" if declarado else "",
    }


def _finitos(valores) -> bool:
    return all(math.isfinite(v) for v in valores)


def cabecera_las(ruta: Path | str) -> dict:
    """Cabecera de LAS, LAZ o COPC."""
    ruta = Path(ruta)
    try:
        c = las.leer_cabecera(ruta)
    except las.NoEsLas as e:
        raise ErrorCabecera(f"{ruta.name}: {e}") from e
    except (OSError, ValueError, struct.error) as e:
        raise ErrorCabecera(f"{ruta.name}: cabecera ilegible ({e})") from e
    tamano = ruta.stat().st_size
    if c.offset_datos > tamano:
        raise ErrorCabecera(
            f"{ruta.name}: truncado (los puntos empiezan en {c.offset_datos} y el archivo mide {tamano})"
        )
    if not c.comprimido and c.longitud_registro:
        esperado = c.offset_datos + c.puntos * c.longitud_registro
        if tamano < esperado:
            raise ErrorCabecera(
                f"{ruta.name}: truncado ({tamano} bytes de {esperado} que declara la cabecera)"
            )
    if not (
        _finitos(c.minimo)
        and _finitos(c.maximo)
        and _finitos(c.escala)
        and _finitos(c.desplazamiento)
    ):
        raise ErrorCabecera(
            f"{ruta.name}: la cabecera trae límites, escala o desplazamiento no finitos"
        )
    if any(c.minimo[i] > c.maximo[i] for i in range(3)) and c.puntos > 0:
        raise ErrorCabecera(f"{ruta.name}: límites mínimos mayores que los máximos")
    formato = "COPC" if c.es_copc else ("LAZ" if c.comprimido else "LAS")
    advertencias = []
    if not c.precision_suficiente_para_float32:
        advertencias.append(
            "float32 pierde precisión con estas coordenadas: restar el desplazamiento de cabecera (ADR 0004)"
        )
    if c.comprimido:
        advertencias.append("datos comprimidos: no se verificó el tamaño de la sección de puntos")
    return {
        "tipo": "NUBE_PUNTOS",
        "formato": formato,
        "version": f"{c.version[0]}.{c.version[1]}",
        "formato_punto": c.formato_de_punto,
        "puntos": c.puntos,
        "comprimido": c.comprimido,
        "bounds": {
            "min": list(c.minimo),
            "max": list(c.maximo),
            "unidades": UNIDADES_SIN_VERIFICAR,
        },
        "escala": list(c.escala),
        "desplazamiento": list(c.desplazamiento),
        "crs_declarado": _crs(c.epsg, c.wkt),
        "software": c.software,
        "vlrs": c.vlrs,
        "tamano_bytes": tamano,
        "sha256": sha256_archivo(ruta),
        "advertencias": advertencias,
    }


def cabecera_geotiff(ruta: Path | str) -> dict:
    """Cabecera de GeoTIFF/BigTIFF; marca si parece COG (teselado con reducciones), sin verificar el orden de IFD."""
    ruta = Path(ruta)
    try:
        c = tiff.leer_cabecera(ruta)
    except tiff.NoEsTiff as e:
        raise ErrorCabecera(f"{ruta.name}: {e}") from e
    except (OSError, ValueError, struct.error) as e:
        raise ErrorCabecera(f"{ruta.name}: cabecera ilegible ({e})") from e
    bounds = None
    if c.origen is not None and c.escala_pixel is not None:
        x0, y0 = c.origen
        sx, sy = c.escala_pixel
        x1, y1 = x0 + c.ancho_px * sx, y0 - c.alto_px * abs(sy)
        bounds = {
            "min": [min(x0, x1), min(y0, y1)],
            "max": [max(x0, x1), max(y0, y1)],
            "unidades": UNIDADES_SIN_VERIFICAR,
        }
    advertencias = []
    if bounds is None:
        advertencias.append(
            "sin georreferencia afín (escala o punto de atadura): no se calculan límites"
        )
    return {
        "tipo": "RASTER",
        "formato": "BIGTIFF" if c.es_bigtiff else "GEOTIFF",
        "ancho_px": c.ancho_px,
        "alto_px": c.alto_px,
        "bandas": c.bandas,
        "bits_por_muestra": c.bits_por_muestra,
        "teselado": c.teselado,
        "reducciones": c.reducciones,
        "candidato_cog": bool(c.teselado and c.reducciones > 0),
        "bounds": bounds,
        "crs_declarado": _crs(c.epsg),
        "software": c.software,
        "tamano_bytes": ruta.stat().st_size,
        "sha256": sha256_archivo(ruta),
        "advertencias": advertencias,
    }


def leer_cabecera(ruta: Path | str) -> dict:
    """Despacha por firma (no por extensión): LASF → nube; II*/MM → TIFF; otra cosa → error."""
    ruta = Path(ruta)
    with open(ruta, "rb") as f:
        firma = f.read(4)
    if firma == las.FIRMA:
        return cabecera_las(ruta)
    if firma[:2] in (b"II", b"MM"):
        return cabecera_geotiff(ruta)
    raise ErrorCabecera(f"{ruta.name}: firma desconocida {firma!r} (se esperaba LASF o TIFF)")
