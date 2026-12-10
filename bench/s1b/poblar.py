"""Crea las bases plantilla del spike S1b: N filas en s1bcore_jobresult y 1000 ítems.

Uso: python poblar.py [sqlite|pg|ambos] [N ...]   (por defecto ambos, 0 100000 1000000 5000000)
Cada corrida de la matriz parte de una copia de la plantilla (mismo estado inicial).
"""

import datetime
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pg

AQUI = Path(__file__).resolve().parent
PLANTILLAS = pg.DATOS / "plantillas"
TAMANOS = [0, 100_000, 1_000_000, 5_000_000]
ITEMS = 1000
LOTE = 200_000


def ruta_sqlite(n: int) -> Path:
    return PLANTILLAS / f"sqlite_{n}.sqlite3"


def nombre_pg(n: int) -> str:
    return f"plantilla_{n}"


def _migrar(env_extra: dict):
    env = {**os.environ, **env_extra}
    subprocess.run(
        [sys.executable, str(AQUI / "manage.py"), "migrate", "-v", "0"],
        check=True,
        env=env,
        cwd=AQUI,
    )


def _filas(n: int):
    for i in range(n):
        yield ("seed", i, i * 0.5)


def crear_sqlite(n: int):
    PLANTILLAS.mkdir(parents=True, exist_ok=True)
    ruta = ruta_sqlite(n)
    for sufijo in ("", "-wal", "-shm"):
        Path(str(ruta) + sufijo).unlink(missing_ok=True)
    _migrar({"S1B_DB": "sqlite", "S1B_SQLITE": str(ruta)})
    con = sqlite3.connect(ruta)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=OFF")
    ahora = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M:%S.%f")
    con.executemany(
        "INSERT INTO s1bcore_item (title, status, version, updated_at) VALUES (?, 'abierta', 1, ?)",
        [(f"seed-{i}", ahora) for i in range(ITEMS)],
    )
    gen = _filas(n)
    while True:
        lote = [f for _, f in zip(range(LOTE), gen, strict=False)]
        if not lote:
            break
        con.executemany("INSERT INTO s1bcore_jobresult (job, n, value) VALUES (?, ?, ?)", lote)
    con.commit()
    con.execute("ANALYZE")
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.close()


def crear_pg(n: int):
    pg.arrancar()
    nombre = nombre_pg(n)
    adm = pg.conectar()
    adm.execute(f'DROP DATABASE IF EXISTS "{nombre}"')
    adm.execute(f'CREATE DATABASE "{nombre}"')
    adm.close()
    _migrar({"S1B_DB": "pg", "S1B_PG_NAME": nombre})
    con = pg.conectar(nombre, autocommit=False)
    ahora = datetime.datetime.now(datetime.UTC)
    with con.cursor() as cur:
        with cur.copy("COPY s1bcore_item (title, status, version, updated_at) FROM STDIN") as copia:
            for i in range(ITEMS):
                copia.write_row((f"seed-{i}", "abierta", 1, ahora))
        with cur.copy("COPY s1bcore_jobresult (job, n, value) FROM STDIN") as copia:
            for fila in _filas(n):
                copia.write_row(fila)
    con.commit()
    con.autocommit = True
    con.execute("VACUUM ANALYZE")
    con.execute("CHECKPOINT")
    con.close()


if __name__ == "__main__":
    motor = sys.argv[1] if len(sys.argv) > 1 else "ambos"
    tamanos = [int(x) for x in sys.argv[2:]] or TAMANOS
    for n in tamanos:
        for m, f in (("sqlite", crear_sqlite), ("pg", crear_pg)):
            if motor in (m, "ambos"):
                t0 = time.time()
                f(n)
                print(f"{m} n={n}: {time.time() - t0:.1f} s", flush=True)
