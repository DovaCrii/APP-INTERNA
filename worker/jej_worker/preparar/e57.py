"""Lectura de E57 para el paquete de nube (ADR 0048): escaneo por escaneo, con la pose de cada uno.

Necesita pye57, numpy y PDAL (entorno `geo`, importados de forma diferida). pye57 aplica la pose y
excluye los puntos con estado inválido; los escaneos esféricos se rechazan. Color e intensidad se
llevan de los límites que declara cada escaneo al rango 0..65535 de LAS; sin límites legibles no se
publican (no se supone la escala).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

MAGIA = b"ASTM-E57"
_XYZ = ("cartesianX", "cartesianY", "cartesianZ")
_COLOR = ("colorRed", "colorGreen", "colorBlue")
_TIPO = [("X", "f8"), ("Y", "f8"), ("Z", "f8"), ("Intensity", "u2")] + [
    (c, "u2") for c in ("Red", "Green", "Blue")
]


class EntradaE57(ValueError):
    """El E57 no se puede preparar tal como viene."""


def es_e57(ruta: Path) -> bool:
    with open(ruta, "rb") as f:
        return f.read(len(MAGIA)) == MAGIA


def _limites(nodo, caja: str, prefijo: str) -> tuple[float, float] | None:
    """(mínimo, máximo) declarados por el escaneo, o None si faltan o no sirven."""
    from pye57.scan_header import _limit_value

    if not nodo.isDefined(caja):
        return None
    hoja = nodo[caja]
    if not (hoja.isDefined(f"{prefijo}Minimum") and hoja.isDefined(f"{prefijo}Maximum")):
        return None
    bajo, alto = (float(_limit_value(hoja[f"{prefijo}{x}"])) for x in ("Minimum", "Maximum"))
    return (bajo, alto) if alto > bajo else None


def _a_16_bits(valores, limites):
    """Valores llevados de sus límites a 0..65535, o None si alguno queda fuera o no es finito."""
    import numpy as np

    bajo, alto = limites
    v = valores.astype(np.float64)
    if not (np.isfinite(v).all() and (v >= bajo).all() and (v <= alto).all()):
        return None
    return np.rint((v - bajo) / (alto - bajo) * 65535).astype(np.uint16)


def abrir(ruta: Path) -> dict:
    """Metadatos del archivo y de cada escaneo. Rechaza lo que no sea cartesiano."""
    import pye57

    try:
        with pye57.E57(str(ruta)) as e57:
            escaneos = []
            for i in range(e57.scan_count):
                cabecera = e57.get_header(i)
                campos = set(cabecera.point_fields)
                if not set(_XYZ) <= campos:
                    raise EntradaE57(
                        f"escaneo {i + 1}: no trae coordenadas cartesianas; las esféricas "
                        "no se admiten"
                    )
                intensidad = _limites(cabecera.node, "intensityLimits", "intensity")
                color = [_limites(cabecera.node, "colorLimits", c) for c in _COLOR]
                escaneos.append(
                    {
                        "registrados": int(cabecera.point_count),
                        "trae": {
                            "intensidad": "intensity" in campos,
                            "color": set(_COLOR) <= campos,
                        },
                        "limites": {
                            "intensidad": intensidad if "intensity" in campos else None,
                            "color": color if set(_COLOR) <= campos and all(color) else None,
                        },
                    }
                )
            raiz = e57.root
            imagenes = len(raiz["images2D"]) if raiz.isDefined("images2D") else 0
            crs = raiz["coordinateMetadata"].value() if raiz.isDefined("coordinateMetadata") else ""
    except EntradaE57:
        raise
    except Exception as e:  # libE57 lanza tipos propios
        raise EntradaE57(f"no se pudo leer el E57 ({type(e).__name__})") from e
    if not escaneos:
        raise EntradaE57("el E57 no trae escaneos")
    return {"escaneos": escaneos, "imagenes": imagenes, "trae_crs": bool(crs.strip())}


def bloques(ruta: Path, info: dict, factor: float, tamano: int) -> Iterator[tuple[int, object]]:
    """(índice de escaneo, puntos válidos en metros) por bloques de hasta `tamano` puntos.

    Un atributo que no se puede leer en algún bloque queda anotado en `info` (`limites` = None):
    el escaneo completo se publica sin él en la pasada siguiente.
    """
    import numpy as np
    import pye57

    with pye57.E57(str(ruta)) as e57:
        for i, escaneo in enumerate(info["escaneos"]):
            limites = escaneo["limites"]
            with e57.open_scan(
                i,
                intensity=escaneo["trae"]["intensidad"],
                colors=escaneo["trae"]["color"],
                ignore_missing_fields=True,
                points_per_chunk=tamano,
            ) as lector:
                for d in lector:
                    a = np.zeros(len(d["cartesianX"]), dtype=_TIPO)
                    for eje, campo in zip("XYZ", _XYZ, strict=True):
                        a[eje] = d[campo] * factor
                        if not np.isfinite(a[eje]).all():
                            raise EntradaE57(
                                f"escaneo {i + 1}: hay coordenadas no finitas en puntos válidos; "
                                "no se borran puntos"
                            )
                    if limites["intensidad"]:
                        v = _a_16_bits(d["intensity"], limites["intensidad"])
                        if v is None:
                            limites["intensidad"] = None
                        else:
                            a["Intensity"] = v
                    if limites["color"]:
                        for destino, campo, lim in zip(
                            ("Red", "Green", "Blue"), _COLOR, limites["color"], strict=True
                        ):
                            v = _a_16_bits(d[campo], lim)
                            if v is None:
                                limites["color"] = None
                                a["Red"] = a["Green"] = a["Blue"] = 0
                                break
                            a[destino] = v
                    yield i, a


def avisos(info: dict, publicados: dict) -> list[str]:
    """Qué color o intensidad del archivo no se ve, y por qué."""
    textos = []
    for atributo, nombre, relleno in (
        ("color", "color", "en negro"),
        ("intensidad", "intensidad", "con intensidad cero"),
    ):
        n = sum(not e["limites"][atributo] for e in info["escaneos"])
        hay = any(e["trae"][atributo] for e in info["escaneos"])
        if publicados[atributo] and n:
            textos.append(
                f"1 escaneo no trae {nombre} legible: sus puntos se muestran {relleno}."
                if n == 1
                else f"{n} escaneos no traen {nombre} legible: sus puntos se muestran {relleno}."
            )
        elif hay and n:
            textos.append(
                f"El archivo trae {nombre} que no se publica: no se puede leer con límites declarados."
            )
    return textos


def escribir_parte(destino: Path, grilla, entero, puntos, paso_m: float, color: bool) -> None:
    """LAZ en la grilla de guardado con los puntos de un bloque."""
    import pdal

    a = puntos.copy()
    mundo = entero + grilla * paso_m
    a["X"], a["Y"], a["Z"] = mundo.T
    escritor = {
        "type": "writers.las",
        "filename": str(destino),
        "compression": "laszip",
        "minor_version": 4,
        "dataformat_id": 7 if color else 6,
    }
    for eje, d in zip("xyz", entero, strict=True):
        escritor[f"scale_{eje}"] = paso_m
        escritor[f"offset_{eje}"] = float(d)
    pdal.Pipeline(json.dumps([escritor]), arrays=[a]).execute()


def unir(
    partes: list[Path], destino: Path, entero, paso_m: float, color: bool, tamano: int
) -> None:
    import pdal

    etapas: list[dict] = [{"type": "readers.las", "filename": str(p)} for p in partes]
    escritor = {
        "type": "writers.las",
        "filename": str(destino),
        "compression": "laszip",
        "minor_version": 4,
        "dataformat_id": 7 if color else 6,
    }
    for eje, d in zip("xyz", entero, strict=True):
        escritor[f"scale_{eje}"] = paso_m
        escritor[f"offset_{eje}"] = float(d)
    pdal.Pipeline(json.dumps([*etapas, {"type": "filters.merge"}, escritor])).execute_streaming(
        tamano
    )
