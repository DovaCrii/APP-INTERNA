"""PostgreSQL local desechable para el spike S1b (datos en bench/s1b/.datos/pg, ignorado por git).

Solo escucha en 127.0.0.1:54329, usuario de prueba `s1b` con auth trust. Sin contraseñas.
Uso: python pg.py init|start|stop|status
"""

import subprocess
import sys
from pathlib import Path

DATOS = Path(__file__).resolve().parent / ".datos"
PGDATA = DATOS / "pg"
PUERTO = 54329
USUARIO = "s1b"


def _run(*args, check=True):
    return subprocess.run(args, check=check, capture_output=True, text=True)


def iniciar_cluster():
    if (PGDATA / "PG_VERSION").exists():
        return
    PGDATA.parent.mkdir(parents=True, exist_ok=True)
    _run(
        "initdb",
        "-D",
        str(PGDATA),
        "-U",
        USUARIO,
        "-E",
        "UTF8",
        "--locale=C",
        "--auth-local=trust",
        "--auth-host=trust",
    )


def arrancar():
    iniciar_cluster()
    if estado():
        return
    opciones = f"-p {PUERTO} -c listen_addresses=127.0.0.1"
    # Sin capturar salida: el postmaster hereda las tuberías y el llamador no terminaría.
    subprocess.run(
        ["pg_ctl", "-D", str(PGDATA), "-l", str(DATOS / "pg.log"), "-o", opciones, "-w", "start"],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def parar():
    if estado():
        _run("pg_ctl", "-D", str(PGDATA), "-m", "fast", "-w", "stop")


def estado() -> bool:
    r = _run("pg_ctl", "-D", str(PGDATA), "status", check=False)
    return r.returncode == 0


def conectar(nombre="postgres", autocommit=True):
    import psycopg

    return psycopg.connect(
        host="127.0.0.1", port=PUERTO, user=USUARIO, dbname=nombre, autocommit=autocommit
    )


if __name__ == "__main__":
    accion = sys.argv[1] if len(sys.argv) > 1 else "status"
    if accion == "init":
        iniciar_cluster()
    elif accion == "start":
        arrancar()
    elif accion == "stop":
        parar()
    print("PostgreSQL activo" if estado() else "PostgreSQL detenido")
