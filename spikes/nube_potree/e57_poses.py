"""E57 sintético con dos poses y lectura escaneo por escaneo (spike E42 T0). Requiere pye57 (venv desechable).

  python -I e57_poses.py crear <carpeta>
  python -I e57_poses.py leer <archivo.e57> <salida.npz>
"""

import ctypes
import json
import sys
import time
from ctypes import wintypes
from pathlib import Path

import numpy as np
import pye57
from pyquaternion import Quaternion

COMUN = np.array([500_040.123, 6_300_050.456, 503.789])  # FIXTURE: punto visto por las dos estaciones
# FIXTURE: (traslación, eje, grados) de cada estación
POSES = [
    (np.array([500_020.0, 6_300_030.0, 502.0]), (0.02, -0.01, 1.0), 30.0),
    (np.array([500_070.0, 6_300_065.0, 501.5]), (-0.015, 0.02, 1.0), 110.0),
]
VALIDOS, INVALIDOS = 200_000, 500


def pico_ram_bytes() -> int:
    # propio proceso: el lanzador del venv es otro proceso y medir desde fuera no sirve
    class C(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("fallos", wintypes.DWORD)] + [(f"v{i}", ctypes.c_size_t) for i in range(8)]
    psapi, kernel = ctypes.WinDLL("psapi"), ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(C), wintypes.DWORD]
    c = C(cb=ctypes.sizeof(C))
    psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return c.v0  # PeakWorkingSetSize


def crear(carpeta: Path) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    g = np.random.default_rng(57)
    destino = carpeta / "dos_estaciones.e57"
    destino.unlink(missing_ok=True)
    with pye57.E57(str(destino), mode="w") as e57:
        for i, (t, eje, grados) in enumerate(POSES):
            q = Quaternion(axis=eje, degrees=grados)
            mundo = t + (g.random((VALIDOS + INVALIDOS, 3)) - 0.5) * (80, 80, 8)
            mundo[0] = COMUN
            local = (mundo - t) @ q.rotation_matrix  # R^T (mundo - t)
            n = len(local)
            estado = np.zeros(n, dtype=np.int8)
            estado[-INVALIDOS:] = 2
            intensidad = (g.random(n) * 0.9).astype(np.float32)
            intensidad[0] = 1.0
            color = g.integers(0, 256, (n, 3)).astype(np.uint8)
            e57.write_scan_raw(
                {"cartesianX": local[:, 0], "cartesianY": local[:, 1], "cartesianZ": local[:, 2],
                 "intensity": intensidad, "colorRed": color[:, 0], "colorGreen": color[:, 1],
                 "colorBlue": color[:, 2], "cartesianInvalidState": estado},
                name=f"estacion {i}", rotation=q.elements, translation=t)
    (carpeta / "comun.json").write_text(json.dumps({"m": COMUN.tolist(), "validos": VALIDOS * len(POSES)}))
    print(destino, destino.stat().st_size, "bytes")


def leer(entrada: Path, salida: Path) -> None:
    inicio = time.perf_counter()
    partes, informe = [], {"escaneos": []}
    with pye57.E57(str(entrada)) as e57:
        informe["imagenes"] = len(e57.root["images2D"]) if e57.root.isDefined("images2D") else 0
        for i in range(e57.scan_count):
            cabecera = e57.get_header(i)
            if "cartesianX" not in cabecera.point_fields:
                raise SystemExit(f"escaneo {i}: coordenadas no cartesianas, se rechaza")
            d = e57.read_scan(i, intensity=True, colors=True, transform=True, ignore_missing_fields=True)
            sin_pose = e57.read_scan(i, transform=False, ignore_missing_fields=True)
            xyz = np.stack([d["cartesianX"], d["cartesianY"], d["cartesianZ"]], axis=1)
            marca = int(np.argmax(d["intensity"]))
            crudo = np.array([sin_pose[c][marca] for c in ("cartesianX", "cartesianY", "cartesianZ")])
            informe["escaneos"].append({
                "registrados": int(cabecera.point_count), "validos": len(xyz),
                "error_punto_comun_mm": float(np.linalg.norm(xyz[marca] - COMUN) * 1000),
                "error_sin_pose_m": float(np.linalg.norm(crudo - COMUN)),
            })
            rgb = np.stack([d["colorRed"], d["colorGreen"], d["colorBlue"]], axis=1).astype(np.uint16) * 257
            partes.append((xyz, np.rint(d["intensity"] * 65535).astype(np.uint16), rgb,
                           np.full(len(xyz), i + 1, dtype=np.uint16)))
    np.savez(salida, **{k: np.concatenate([p[j] for p in partes])
                        for j, k in enumerate(("xyz", "intensidad", "rgb", "escaneo"))})
    informe["segundos"] = round(time.perf_counter() - inicio, 2)
    informe["pico_ram_mb"] = round(pico_ram_bytes() / 2**20, 1)
    print(json.dumps(informe))


if __name__ == "__main__":
    if sys.argv[1] == "crear":
        crear(Path(sys.argv[2]))
    else:
        leer(Path(sys.argv[2]), Path(sys.argv[3]))
