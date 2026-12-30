"""Genera nubes LAZ sintéticas (FIXTURE) para medir el rendimiento del visor (ficha R1, T5).

Uso (entorno `geo`, necesita PDAL):
    python scripts/gen_nubes_fx.py --salida <carpeta fuera del repo> [--millones 1 10 50]

Misma semilla, mismos puntos. Se niega a escribir dentro de un repositorio y nunca sobrescribe.
Todos los números son FIXTURE: una superficie inventada, sin relación con ningún levantamiento.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent

SEMILLA = 20261229  # FIXTURE
BLOQUE = 1_000_000  # puntos por tramo: acota la memoria; cambiarlo cambia los puntos
LADO_M = 100.0  # FIXTURE: extensión de la superficie inventada
ONDA_M = 2.0  # FIXTURE: amplitud de la superficie
RUIDO_M = 0.01  # FIXTURE
PASO_M = 0.001  # FIXTURE: escala del LAZ
CAMPOS = [("X", "f8"), ("Y", "f8"), ("Z", "f8"), ("Intensity", "u2")]
CAMPOS += [("Red", "u2"), ("Green", "u2"), ("Blue", "u2")]


def bloque(numero: int, puntos: int, semilla: int = SEMILLA) -> np.ndarray:
    """Puntos del tramo `numero`: dependen solo de la semilla, el número y la cantidad."""
    g = np.random.default_rng([semilla, numero])
    a = np.zeros(puntos, dtype=CAMPOS)
    x, y = g.uniform(0, LADO_M, puntos), g.uniform(0, LADO_M, puntos)
    z = ONDA_M * np.sin(x / 10) * np.cos(y / 10) + g.normal(0, RUIDO_M, puntos)
    a["X"], a["Y"], a["Z"] = x, y, z
    a["Intensity"] = g.integers(1, 60_000, puntos)
    a["Red"] = (x / LADO_M * 65535).astype("u2")
    a["Green"] = (y / LADO_M * 65535).astype("u2")
    a["Blue"] = g.integers(0, 65535, puntos)
    return a


def carpeta_de_salida(ruta: Path) -> Path:
    """La carpeta resuelta; falla si cae dentro de este repo o de cualquier otro."""
    destino = ruta.resolve()
    if destino.is_relative_to(RAIZ) or any(
        (p / ".git").exists() for p in (destino, *destino.parents)
    ):
        raise ValueError(f"No se escribe dentro de un repositorio: {destino}")
    return destino


def escribir(destino: Path, total: int, semilla: int = SEMILLA) -> Path:
    import pdal

    destino.mkdir(parents=True, exist_ok=True)
    ruta = destino / f"fx_nube_{total}.laz"
    if ruta.exists():
        raise FileExistsError(f"Ya existe y no se sobrescribe: {ruta}")
    tamano = min(BLOQUE, total)
    memoria = np.zeros(tamano, dtype=CAMPOS)
    hechos = [0, 0]  # puntos, tramos

    def llenar() -> int:
        n = min(tamano, total - hechos[0])
        if n:
            memoria[:n] = bloque(hechos[1], n, semilla)
            hechos[0] += n
            hechos[1] += 1
        return n

    escritor = {
        "type": "writers.las",
        "filename": str(ruta),
        "compression": "laszip",
        "minor_version": 4,
        "dataformat_id": 7,
        "system_id": "FIXTURE",
        "software_id": "gen_nubes_fx FIXTURE",
        "creation_year": 2026,
        "creation_doy": 1,
    }
    for eje in "xyz":
        escritor[f"scale_{eje}"] = PASO_M
        escritor[f"offset_{eje}"] = 0.0
    tuberia = pdal.Pipeline(json.dumps([escritor]), arrays=[memoria], stream_handlers=[llenar])
    tuberia.execute_streaming(chunk_size=tamano)
    return ruta


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Nubes LAZ sintéticas (FIXTURE).")
    p.add_argument("--salida", type=Path, required=True, help="carpeta fuera del repo")
    p.add_argument("--millones", type=int, nargs="+", default=[1, 10, 50])
    args = p.parse_args(argv)
    try:
        destino = carpeta_de_salida(args.salida)
        for m in args.millones:
            print(f"FIXTURE: {escribir(destino, m * 1_000_000)}")
    except (ValueError, FileExistsError) as e:
        print(f"gen-nubes-fx: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
