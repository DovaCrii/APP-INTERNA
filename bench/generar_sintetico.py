"""Línea sintética grande y determinista para bench (FIXTURE; no es un parámetro de proyecto)."""

from __future__ import annotations

import copy
import random

RELOJES = {
    "diseno": {
        "valor": "2026-12-09T00:00:00Z",
        "procedencia": "FIXTURE",
        "fuente": "bench sintético",
    },
    "captura": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
    "planificacion": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
    "ejecucion": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
}


def linea_sintetica(n_nodos: int = 10_000, semilla: int = 42) -> dict:
    """Línea de n_nodos en zigzag suave, tramos de ~10 m, un soporte cada 4 tramos."""
    rng = random.Random(semilla)
    nodos, tramos, soportes = [], [], []
    e, n, el = 300000.0, 6000000.0, 100.0
    for i in range(n_nodos):
        tipo = "TIE_IN" if i == 0 else "TIE_OUT" if i == n_nodos - 1 else "LIBRE"
        nodos.append({"id": f"SY-L1-N{i + 1:05d}", "tipo": tipo, "e_m": e, "n_m": n, "el_m": el})
        e += 10.0 * (0.5 + rng.random())
        n += 3.0 * (rng.random() - 0.5)
        el -= 0.05
    for i in range(n_nodos - 1):
        tramos.append(
            {
                "id": f"SY-L1-S{i + 1:05d}",
                "desde": nodos[i]["id"],
                "hasta": nodos[i + 1]["id"],
                "od_mm": 100.0,
                "sdr": 10.0,
                "material": "FX-MAT-A",
                "spec_ref": "FX-SPEC@1",
            }
        )
        if i % 4 == 0:
            soportes.append(
                {
                    "id": f"SY-L1-SP{i + 1:05d}",
                    "tipo": "FX-SOP-TIPO-A",
                    "tramo": tramos[-1]["id"],
                    "offset_m": 0.0,
                    "catalog_item": "FX-SOP-A",
                }
            )
    return {
        "schema": "jej.route-model/1",
        "es_fixture": True,
        "linea": {"id": "SY-L1", "codigo": "SY-L1", "dueno": "PLATAFORMA"},
        "georeference_id": "FX-GEO-1",
        "nodos": nodos,
        "tramos": tramos,
        "componentes": [],
        "soportes": soportes,
        "relojes": RELOJES,
    }


def mover_fraccion(
    route: dict, fraccion: float = 0.01, delta_mm: float = 50.0, semilla: int = 7
) -> dict:
    """Copia con `fraccion` de nodos intermedios desplazados `delta_mm` en N."""
    rng = random.Random(semilla)
    r = copy.deepcopy(route)
    candidatos = list(range(1, len(r["nodos"]) - 1))
    for i in rng.sample(candidatos, int(len(candidatos) * fraccion)):
        r["nodos"][i]["n_m"] += delta_mm / 1000.0
    return r
