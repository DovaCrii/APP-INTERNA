"""Casos C2 del ADR 0048: desplazamiento original no entero y extensión máxima. Spike E42 T0.

  python -B casos.py crear <carpeta>
  python -B casos.py verificar <carpeta_potree> <caso.npz>

Flujo que se mide: LAZ original (su paso y desplazamiento) -> grilla de 2^-17 m con desplazamiento
entero y redondeo al más cercano -> PotreeConverter -> enteros originales recuperados al redondear.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pdal

import verificar as v

PASO = 2.0**-17


def leer_las(ruta: Path) -> np.ndarray:
    p = pdal.Pipeline(json.dumps([{"type": "readers.las", "filename": str(ruta)}]))
    p.execute()
    return np.stack([p.arrays[0][e] for e in "XYZ"], axis=1)


def escribir_las(ruta: Path, xyz: np.ndarray, paso: float, offset) -> None:
    a = np.zeros(len(xyz), dtype=[("X", "f8"), ("Y", "f8"), ("Z", "f8"), ("Intensity", "u2")])
    a["X"], a["Y"], a["Z"] = xyz.T
    etapa = {"type": "writers.las", "filename": str(ruta), "compression": "laszip", "minor_version": 4, "dataformat_id": 6}
    for i, e in enumerate("xyz"):
        etapa[f"scale_{e}"], etapa[f"offset_{e}"] = paso, float(offset[i])
    pdal.Pipeline(json.dumps([etapa]), arrays=[a]).execute()


def caso(carpeta: Path, nombre: str, enteros: np.ndarray, paso: float, offset: np.ndarray) -> None:
    original = carpeta / f"{nombre}.original.laz"
    escribir_las(original, offset + enteros * paso, paso, offset)
    xyz = leer_las(original)
    leidos = np.rint((xyz - offset) / paso).astype(np.int64)
    assert np.array_equal(leidos, enteros)  # el LAZ original guarda exactamente estos enteros
    entero = np.floor(xyz.min(axis=0))
    escribir_las(carpeta / f"{nombre}.laz", entero + np.rint((xyz - entero) / PASO) * PASO, PASO, entero)
    np.savez(carpeta / f"{nombre}.npz", enteros=enteros, paso=paso, offset=offset)


def crear(carpeta: Path) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    g = np.random.default_rng(48)
    n = 200_000
    # FIXTURE: desplazamiento no entero (,37), paso 0,0001 m, coordenadas negativas
    caso(carpeta, "desfasado", g.integers(-1_500_000, 1_500_000, (n, 3)) // np.array([1, 1, 10]),
         0.0001, np.array([-500_000.37, -6_300_000.37, -100.37]))
    for lado in (8191, 8193):
        enteros = g.integers(0, (lado * 1000, 300_000, 30_000), (n, 3))
        enteros[0], enteros[1] = (0, 0, 0), (lado * 1000, 300_000, 30_000)  # fija la extensión exacta
        caso(carpeta, f"ext{lado}", enteros, 0.001, np.array([500_000.0, 6_300_000.0, 500.0]))


def verificar(potree: Path, npz: Path) -> None:
    meta, bloques, desp, _ = v.leer(potree)
    d = np.load(npz)
    mundo = np.vstack([v.campo(b, desp["position"], "<i4", 3) * np.array(meta["scale"]) + np.array(meta["offset"])
                       for b in bloques.values()])
    recuperado = np.rint((mundo - d["offset"]) / float(d["paso"])).astype(np.int64)
    iguales = len(recuperado) == len(d["enteros"]) and bool(np.array_equal(v.ordenar(recuperado), v.ordenar(d["enteros"])))
    paso_ok = meta["scale"] == [PASO] * 3
    print(json.dumps({"caso": npz.stem, "puntos": len(d["enteros"]), "publicados": len(mundo),
                      "escala_publicada": meta["scale"], "escala_es_2e-17": paso_ok,
                      "enteros_originales_iguales": iguales}))


if __name__ == "__main__":
    if sys.argv[1] == "crear":
        crear(Path(sys.argv[2]))
    else:
        verificar(Path(sys.argv[2]), Path(sys.argv[3]))
