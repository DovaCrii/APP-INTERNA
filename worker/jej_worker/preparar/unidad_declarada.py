"""Contrasta la unidad declarada (la del proyecto) con la que trae el archivo (ADR 0055).

Solo mira unidades: nunca convierte según el CRS ni valida EPSG o datum (C-15 abierta). Las coordenadas se siguen
llevando a metros con el factor declarado. Necesita PDAL y pyproj (entorno `geo`, importados de forma diferida).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from jej_paquete.carpeta import EntradaInvalida

#: Identidad numérica entre factores, no una tolerancia de ingeniería.
TOLERANCIA_REL = 1e-9
AVISO_ILEGIBLE = "No se pudo leer la unidad del sistema de coordenadas del archivo: no se comprobó contra la declarada."
#: «Reintentar» repite la misma orden: el motivo dice cómo salir
SALIDA = "Descártela y suba el archivo correcto, o pida revisar la unidad del proyecto."
MSJ_GRADOS = (
    "El archivo parece estar en grados. Expórtelo en coordenadas proyectadas, "
    "en la unidad del proyecto."
)
_NOMBRES = {
    1.0: "metro",
    0.001: "milímetro",
    0.3048: "pie internacional",
    1200 / 3937: "pie topográfico de EE. UU.",
}


def _nombre(factor: float, otro: str) -> str:
    return next(
        (
            n
            for f, n in _NOMBRES.items()
            if math.isclose(factor, f, rel_tol=TOLERANCIA_REL, abs_tol=0.0)
        ),
        otro,
    )


def _wkt(origen: Path) -> str:
    """WKT del CRS que PDAL lee de un LAS/LAZ (compuesto si hay vertical), o vacío."""
    import pdal

    datos = pdal.Pipeline(json.dumps([{"type": "readers.las", "filename": str(origen)}])).quickinfo
    srs = datos.get("readers.las", {}).get("srs") or {}
    return srs.get("compoundwkt") or srs.get("wkt") or ""


def declara_grados(origen: Path) -> bool:
    """Solo `True` si el CRS del archivo se lee y es geográfico: ante la duda, no se afirma."""
    try:
        from pyproj import CRS

        crs = CRS.from_wkt(_wkt(origen))
        return any(p.is_geographic for p in crs.sub_crs_list or [crs])
    except Exception:  # sin CRS o ilegible
        return False


def comprobar(origen: Path, formato: str, trae_crs: bool, unidad_lineal: dict) -> list[str]:
    """Lanza `EntradaInvalida` si el archivo contradice la unidad declarada; devuelve avisos para el manifiesto."""
    factor, proyecto = float(unidad_lineal["factor_a_m"]), str(unidad_lineal["nombre"])
    if formato == "E57":  # el E57 va en metros (ASTM E2807)
        if not math.isclose(factor, 1.0, rel_tol=TOLERANCIA_REL, abs_tol=0.0):
            raise EntradaInvalida(f"El E57 va en metros y el proyecto usa {proyecto}. {SALIDA}")
        return []
    if not trae_crs:
        return []
    from pyproj import CRS

    try:
        texto = _wkt(origen)
        if not texto:
            return [AVISO_ILEGIBLE]
        crs = CRS.from_wkt(texto)
        partes = crs.sub_crs_list or [crs]
        if any(p.is_geographic for p in partes):
            raise EntradaInvalida(MSJ_GRADOS)
        ejes = [(e.unit_conversion_factor, e.unit_name) for p in partes for e in p.axis_info]
    except EntradaInvalida:
        raise
    except Exception:  # CRS ilegible: no decide, se avisa
        return [AVISO_ILEGIBLE]
    if not ejes:
        return [AVISO_ILEGIBLE]
    for f, nombre in ejes:
        if not math.isclose(f, factor, rel_tol=TOLERANCIA_REL, abs_tol=0.0):
            raise EntradaInvalida(
                f"El archivo declara {_nombre(f, nombre)} y el proyecto usa {proyecto}. {SALIDA}"
            )
    return []
