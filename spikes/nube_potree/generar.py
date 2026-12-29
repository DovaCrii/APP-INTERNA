"""FIXTURE sintético -> LAZ (spike E42 T0, desechable). Python del entorno con PDAL.

  python -B generar.py sintetica <puntos> <carpeta> [escala]
  python -B generar.py desde-npz <entrada.npz> <carpeta> [escala]

escala: resolución de guardado en metros. 0.001 (por defecto del FIXTURE) o una potencia de dos, p. ej. 2^-17.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pdal

# FIXTURE: coordenadas grandes inventadas, no son de ningún proyecto.
ORIGEN = np.array([500_000.0, 6_300_000.0, 500.0])
EXTENSION = np.array([400.0, 300.0, 30.0])  # > 256 m por eje: hay nodos grandes
CONOCIDO = np.array([500_123.456, 6_300_234.567, 512.345])
PASO_FUENTE = 0.001  # FIXTURE: los datos sintéticos "vienen" en milímetros


def escribir(carpeta: Path, nombre: str, xyz, intensidad, rgb, origen_id=None, escala=PASO_FUENTE) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    offset = np.floor(xyz.min(axis=0))
    campos = [("X", "f8"), ("Y", "f8"), ("Z", "f8"), ("Intensity", "u2"),
              ("Red", "u2"), ("Green", "u2"), ("Blue", "u2"), ("PointSourceId", "u2")]
    a = np.zeros(len(xyz), dtype=campos)
    a["X"], a["Y"], a["Z"] = xyz.T
    a["Intensity"] = intensidad
    a["Red"], a["Green"], a["Blue"] = rgb.T
    if origen_id is not None:
        a["PointSourceId"] = origen_id
    destino = carpeta / f"{nombre}.laz"
    paso = {
        "type": "writers.las", "filename": str(destino), "compression": "laszip",
        "minor_version": 4, "dataformat_id": 7,
        "scale_x": escala, "scale_y": escala, "scale_z": escala,
        "offset_x": offset[0], "offset_y": offset[1], "offset_z": offset[2],
    }
    pdal.Pipeline(json.dumps([paso]), arrays=[a]).execute()
    # verdad: lo que quedó guardado (entero * escala + offset), leído del propio LAZ
    p = pdal.Pipeline(json.dumps([{"type": "readers.las", "filename": str(destino)}]))
    p.execute()
    r = p.arrays[0]
    np.savez(carpeta / f"{nombre}.verdad.npz",
             pasos=np.stack([np.rint((r[e] - offset[i]) / escala) for i, e in enumerate("XYZ")], axis=1).astype(np.int64),
             escala=escala, offset=offset, fuente=xyz, intensidad=r["Intensity"], rgb=np.stack([r["Red"], r["Green"], r["Blue"]], axis=1))
    return destino


def sufijo(escala: float) -> str:
    return "" if escala == PASO_FUENTE else f"_b{round(-np.log2(escala))}"


def sintetica(n: int, carpeta: Path, escala: float) -> None:
    g = np.random.default_rng(42)
    xyz = ORIGEN + g.random((n, 3)) * EXTENSION
    # terreno ondulado (80 %) y el resto disperso
    t = int(n * 0.8)
    xyz[:t, 2] = ORIGEN[2] + 8 + 4 * np.sin(xyz[:t, 0] / 23) * np.cos(xyz[:t, 1] / 31) + g.random(t) * 0.02
    xyz = ORIGEN + np.rint((xyz - ORIGEN) / PASO_FUENTE) * PASO_FUENTE
    intensidad = g.integers(0, 60_000, n).astype(np.uint16)
    rgb = g.integers(0, 256, (n, 3)).astype(np.uint16) * 257
    xyz[0], intensidad[0], rgb[0] = CONOCIDO, 65_535, (65_535, 0, 0)  # punto conocido, único por intensidad
    print(escribir(carpeta, f"nube_{n}{sufijo(escala)}", xyz, intensidad, rgb, escala=escala))
    (carpeta / "conocido.json").write_text(json.dumps({"m": CONOCIDO.tolist(), "intensidad": 65535}))


def desde_npz(entrada: Path, carpeta: Path, escala: float) -> None:
    d = np.load(entrada)
    print(escribir(carpeta, entrada.stem + sufijo(escala), d["xyz"], d["intensidad"], d["rgb"], d["escaneo"], escala))


if __name__ == "__main__":
    paso = sys.argv[4] if len(sys.argv) > 4 else str(PASO_FUENTE)
    paso = 2.0 ** int(paso[2:]) if paso.startswith("2^") else float(paso)
    if sys.argv[1] == "sintetica":
        sintetica(int(sys.argv[2]), Path(sys.argv[3]), paso)
    else:
        desde_npz(Path(sys.argv[2]), Path(sys.argv[3]), paso)
