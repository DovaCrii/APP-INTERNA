"""Pegamento del worker para volúmenes (T7): lee dos MDT y llama al kernel (`jej_kernel.topo_volumenes`)."""

from __future__ import annotations

from pathlib import Path

from jej_kernel import topo_volumenes

from jej_worker import topo_mdt


def entre_mdt(ruta_a: Path | str, marco_a: str, ruta_b: Path | str, marco_b: str) -> dict:
    """Volumen A − B entre dos MDT. Los marcos los dan los derivados de cada MDT (no el archivo)."""
    a, b = topo_mdt.leer_mdt(ruta_a), topo_mdt.leer_mdt(ruta_b)
    if (a["ancho_celda_m"], a["alto_celda_m"], a["nodata"]) != (
        b["ancho_celda_m"],
        b["alto_celda_m"],
        b["nodata"],
    ):
        return topo_volumenes.no_evaluado("GRILLAS_DISTINTAS")
    return topo_volumenes.volumen_prismas(
        a["celdas"],
        b["celdas"],
        ancho_celda_m=a["ancho_celda_m"],
        alto_celda_m=a["alto_celda_m"],
        nodata=a["nodata"],
        marco_a=marco_a,
        marco_b=marco_b,
        origen_a=a["origen"],
        origen_b=b["origen"],
    )
