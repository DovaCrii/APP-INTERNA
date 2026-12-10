"""Microbenchmark S1b: 30 hilos conectar-consultar-cerrar sobre SQLite WAL, con y sin conexión ancla.

Uso: python microbench_ancla.py 1|0   (1 = con una conexión permanente abierta).
Requiere las plantillas de poblar.py. Imprime n, p50 y p95 (ms) por tamaño.
"""

import shutil
import sqlite3
import statistics
import sys
import threading
import time
from pathlib import Path

ANCLA = sys.argv[1] == "1"
PLANTILLAS = Path(__file__).resolve().parent / ".datos" / "plantillas"
TMP = Path(__file__).resolve().parent / ".datos" / "run"
CONSULTA = "SELECT id FROM s1bcore_item ORDER BY id DESC LIMIT 50"


def abrir(ruta):
    c = sqlite3.connect(ruta, timeout=5)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA busy_timeout=5000")
    return c


def hilo(ruta, fin, salida, escribe):
    while time.time() < fin:
        t0 = time.perf_counter()
        c = abrir(ruta)
        if escribe:
            c.execute("BEGIN IMMEDIATE")
            c.execute("UPDATE s1bcore_item SET version=version+1 WHERE id=1")
            c.commit()
        c.execute(CONSULTA).fetchall()
        c.close()
        salida.append((time.perf_counter() - t0) * 1000)
        time.sleep(0.05)


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        for n in (1_000_000, 5_000_000):
            d = TMP / f"mb_{n}.sqlite3"
            for suf in ("", "-wal", "-shm"):
                Path(str(d) + suf).unlink(missing_ok=True)
            shutil.copyfile(PLANTILLAS / f"sqlite_{n}.sqlite3", d)
            ancla = abrir(str(d)) if ANCLA else None
            if ancla:
                ancla.execute(CONSULTA).fetchall()
            salida: list[float] = []
            fin = time.time() + 8
            hilos = [
                threading.Thread(target=hilo, args=(str(d), fin, salida, i % 5 == 0))
                for i in range(30)
            ]
            for t in hilos:
                t.start()
            for t in hilos:
                t.join()
            if ancla:
                ancla.close()
            salida.sort()
            p95 = salida[int(len(salida) * 0.95)]
            modo = "ancla" if ANCLA else "sin ancla"
            print(f"{modo} {n} n={len(salida)} p50={statistics.median(salida):.1f} p95={p95:.1f}")


main()
