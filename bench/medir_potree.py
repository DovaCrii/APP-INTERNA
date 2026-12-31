"""Mide `preparar nube` con el PotreeConverter real sobre una nube FIXTURE (encargo 66, T0). Solo Linux.

  pixi run --frozen -e conversion python bench/medir_potree.py --convertidor <ruta> --puntos <n> \
      --corridas <n> --carpeta <carpeta de trabajo> --version-convertidor <versión> [--cpus 4-7]

Cada corrida usa el camino de producción (`nube.preparar`), que exige el mismo conteo y la misma huella por
punto: una diferencia hace fallar la corrida (se siguen las demás y el guion termina con código 1). Exige
además que el manifiesto declare la versión pedida y el SHA-256 del ejecutable. Informa por corrida el tiempo, el pico de RAM y de hilos del
convertidor, el pico de RAM de Python y el disco máximo de la carpeta (muestreo cada 0,2 s: son mínimos).
Los límites de memoria y de CPU se imponen por fuera (por ejemplo con `systemd-run`); `--cpus` solo fija la
afinidad del proceso y de sus hijos.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "server"), str(RAIZ / "worker")]

PUNTOS_POR_PARTE = 10_000_000  # solo acota la memoria del generador


def generar(destino: Path, puntos: int) -> None:
    """Nube FIXTURE (coordenadas inventadas, paso 0,001 m), escrita en flujo: no carga todo en memoria."""
    import pdal

    lado_x, lado_y, lado_z = 400.0, 300.0, 30.0
    cajas = f"([500000, {500000 + lado_x}], [6300000, {6300000 + lado_y}], [500, {500 + lado_z}])"
    etapas = [
        {"type": "readers.faux", "bounds": cajas, "count": puntos, "mode": "uniform", "seed": 42},
        {
            "type": "filters.assign",
            "value": [
                "Intensity = (X - 500000) * 100",
                "Red = (X - 500000) * 100",
                "Green = (Y - 6300000) * 100",
                "Blue = (Z - 500) * 2000",
            ],
        },
        {
            "type": "writers.las",
            "filename": str(destino),
            "compression": "laszip",
            "minor_version": 4,
            "dataformat_id": 7,
            "scale_x": 0.001,
            "scale_y": 0.001,
            "scale_z": 0.001,
            "offset_x": 500_000,
            "offset_y": 6_300_000,
            "offset_z": 500,
        },
    ]
    pdal.Pipeline(json.dumps(etapas)).execute_streaming(min(puntos, PUNTOS_POR_PARTE))


def _estado(pid: str) -> dict[str, str]:
    try:
        lineas = Path(f"/proc/{pid}/status").read_text().splitlines()
    except OSError:  # el proceso terminó entre listarlo y leerlo
        return {}
    return dict(x.split(":\t", 1) for x in lineas if ":\t" in x)


def _ocupado(carpeta: Path) -> int:
    total = 0
    for raiz, _, nombres in os.walk(carpeta):
        for n in nombres:
            try:
                total += os.stat(os.path.join(raiz, n)).st_blocks * 512
            except OSError:  # temporal borrado mientras se recorría
                pass
    return total


class Muestreo(threading.Thread):
    def __init__(self, carpeta: Path):
        super().__init__(daemon=True)
        self.carpeta, self.fin = carpeta, threading.Event()
        self.ram_kb = self.hilos = self.ram_python_kb = self.disco = 0

    def run(self) -> None:
        yo = str(os.getpid())
        while not self.fin.wait(0.2):
            propio = _estado(yo).get("VmRSS", "0").split()[0]
            self.ram_python_kb = max(self.ram_python_kb, int(propio))
            self.disco = max(self.disco, _ocupado(self.carpeta))
            for pid in filter(str.isdigit, os.listdir("/proc")):
                e = _estado(pid)
                if e.get("PPid") == yo and e.get("Name", "").startswith("PotreeConv"):
                    self.ram_kb = max(self.ram_kb, int(e.get("VmHWM", "0").split()[0]))
                    self.hilos = max(self.hilos, int(e.get("Threads", "0")))


def _cpus(texto: str) -> set[int]:
    cpus: set[int] = set()
    for tramo in texto.split(","):
        desde, _, hasta = tramo.partition("-")
        cpus.update(range(int(desde), int(hasta or desde) + 1))
    return cpus


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--convertidor", type=Path, required=True)
    p.add_argument("--puntos", type=int, required=True)
    p.add_argument("--corridas", type=int, required=True)
    p.add_argument("--version-convertidor", required=True)
    p.add_argument("--carpeta", type=Path, required=True, help="no debe existir; queda al terminar")
    p.add_argument("--cpus", help="afinidad, por ejemplo 4-7")
    a = p.parse_args()
    if a.puntos < 1 or a.corridas < 1:
        p.error("--puntos y --corridas deben ser mayores que cero")
    if a.cpus:
        os.sched_setaffinity(0, _cpus(a.cpus))

    from jej_worker.preparar import nube

    a.carpeta.mkdir(parents=True)
    origen = a.carpeta / "medicion_fx.laz"
    t = time.monotonic()
    generar(origen, a.puntos)
    print(
        f"FIXTURE: {a.puntos} puntos, {origen.stat().st_size} bytes, {time.monotonic() - t:.1f} s; "
        f"CPU disponibles: {len(os.sched_getaffinity(0))} de {os.cpu_count()}",
        flush=True,
    )
    huella_exe = hashlib.sha256(a.convertidor.read_bytes()).hexdigest()
    fallidas = 0
    for i in range(1, a.corridas + 1):
        destino = a.carpeta / f"paquete_{i}"
        m = Muestreo(a.carpeta)
        m.start()
        t = time.monotonic()
        try:
            r = nube.preparar(
                origen,
                destino,
                id_paquete=f"FX-PAQ-MEDICION-{i}",
                es_fixture=True,
                unidad_lineal={"nombre": "metre", "factor_a_m": 1.0, "fuente": "FIXTURE"},
                convertidor=a.convertidor,
                version_convertidor=a.version_convertidor,
            )
        except nube.ErrorConversion as e:
            fallidas += 1
            print(f"corrida {i}: FALLA ({e}); {time.monotonic() - t:.1f} s", flush=True)
            continue
        finally:
            m.fin.set()
            m.join()
        declarado = next(h for h in r["herramientas"] if h["nombre"] == "PotreeConverter")
        if (declarado["version"], declarado["sha256"]) != (a.version_convertidor, huella_exe):
            raise SystemExit(f"el manifiesto declara {declarado} y no el ejecutable usado")
        print(
            f"corrida {i}: {r['nube']['puntos_publicados_adim']} puntos con conteo y huella iguales; "
            f"{time.monotonic() - t:.1f} s; convertidor {m.ram_kb // 1024} MB y {m.hilos} hilos; "
            f"Python {m.ram_python_kb // 1024} MB; disco máximo {m.disco / 1e9:.2f} GB",
            flush=True,
        )
        shutil.rmtree(destino)
    print(
        f"{a.corridas - fallidas} de {a.corridas} corridas coinciden; "
        f"{a.version_convertidor}, SHA-256 {huella_exe}"
    )
    return 1 if fallidas else 0


if __name__ == "__main__":
    sys.exit(main())
