"""Orquestador de la matriz S1b: {SQLite WAL IMMEDIATE, PostgreSQL} x {con, sin jobs} x tamaños x reps.

Cada corrida parte de una copia de la plantilla (poblar.py), levanta uvicorn (1 proceso, como en S1),
opcionalmente 2 `db_worker` + alimentador de jobs (2 jobs de 20 s cada 25 s, como heavy_loop.py de S1)
y ejecuta load_test.py. Los resultados se anexan a resultados/matriz.jsonl (reanudable).

Uso:
  python matriz.py [--reps 3] [--segundos 60] [--tamanos 0 100000 ...] [--motores sqlite pg]
                   [--jobs 0 1] [--etiqueta matriz] [--pyspy]
"""

import argparse
import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pg
import poblar

AQUI = Path(__file__).resolve().parent
RESULTADOS = AQUI / "resultados"
LOGS = pg.DATOS / "logs"
RUN = pg.DATOS / "run"
BASE = "http://127.0.0.1:8000"
UMBRAL_P95_MS = 200


def matar(proc: subprocess.Popen | None):
    if proc is None or proc.poll() is not None:
        return
    subprocess.run(
        ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
        capture_output=True,
        check=False,
    )
    proc.wait(timeout=30)


def restaurar(motor: str, n: int):
    if motor == "sqlite":
        RUN.mkdir(parents=True, exist_ok=True)
        for suf in ("", "-wal", "-shm"):
            Path(str(RUN / "db.sqlite3") + suf).unlink(missing_ok=True)
        shutil.copyfile(poblar.ruta_sqlite(n), RUN / "db.sqlite3")
    else:
        pg.arrancar()
        adm = pg.conectar()
        adm.execute("DROP DATABASE IF EXISTS s1b_run WITH (FORCE)")
        adm.execute(f'CREATE DATABASE s1b_run TEMPLATE "{poblar.nombre_pg(n)}"')
        adm.close()


def entorno(motor: str) -> dict:
    return {
        "S1B_ANCLA": os.environ.get("S1B_ANCLA", "0"),
        **os.environ,
        "S1B_DB": motor,
        "S1B_PG_NAME": "s1b_run",
        "S1B_SQLITE": str(RUN / "db.sqlite3"),
        "PYTHONPATH": str(AQUI),
    }


def _log(nombre: str):
    LOGS.mkdir(parents=True, exist_ok=True)
    return open(LOGS / nombre, "w", encoding="utf-8")  # noqa: SIM115


def lanzar(args: list[str], motor: str, log: str) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, *args],
        cwd=AQUI,
        env=entorno(motor),
        stdout=_log(log),
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
    )


def esperar_servidor(proc: subprocess.Popen, limite=60):
    t0 = time.time()
    while time.time() - t0 < limite:
        if proc.poll() is not None:
            raise RuntimeError("el servidor terminó al arrancar (ver .datos/logs/servidor.log)")
        try:
            with urllib.request.urlopen(f"{BASE}/api/items?limit=1", timeout=2) as r:
                if r.status == 200:
                    return
        except OSError:
            time.sleep(0.3)
    raise RuntimeError("el servidor no respondió")


def alimentar_jobs(parar: threading.Event):
    n = 0
    while not parar.is_set():
        for k in range(2):
            try:
                req = urllib.request.Request(
                    f"{BASE}/api/jobs/heavy?name=h{n}_{k}&seconds=20", method="POST"
                )
                urllib.request.urlopen(req, timeout=30).read()
            except OSError:
                pass
        n += 1
        parar.wait(25)


def estadisticas_bd(motor: str) -> dict:
    out = {}
    if motor == "sqlite":
        ruta = RUN / "db.sqlite3"
        con = sqlite3.connect(ruta)
        out["filas_jobresult"] = con.execute("SELECT count(*) FROM s1bcore_jobresult").fetchone()[0]
        out["filas_item"] = con.execute("SELECT count(*) FROM s1bcore_item").fetchone()[0]
        estados = con.execute(
            "SELECT status, count(*) FROM django_tasks_database_dbtaskresult GROUP BY status"
        ).fetchall()
        con.close()
        out["bytes_bd"] = sum(
            Path(str(ruta) + s).stat().st_size for s in ("", "-wal") if Path(str(ruta) + s).exists()
        )
    else:
        con = pg.conectar("s1b_run")
        out["filas_jobresult"] = con.execute("SELECT count(*) FROM s1bcore_jobresult").fetchone()[0]
        out["filas_item"] = con.execute("SELECT count(*) FROM s1bcore_item").fetchone()[0]
        estados = con.execute(
            "SELECT status, count(*) FROM django_tasks_database_dbtaskresult GROUP BY status"
        ).fetchall()
        out["bytes_bd"] = con.execute("SELECT pg_database_size('s1b_run')").fetchone()[0]
        con.close()
    out["jobs_por_estado"] = {k: v for k, v in estados}
    return out


def una_corrida(motor, jobs, n, rep, segundos, etiqueta, pyspy=False) -> dict:
    warm = 5
    restaurar(motor, n)
    servidor = lanzar(
        ["-m", "uvicorn", "s1b_app.asgi:application", "--host", "127.0.0.1", "--port", "8000"]
        + ["--log-level", "warning"],
        motor,
        "servidor.log",
    )
    workers: list[subprocess.Popen] = []
    parar = threading.Event()
    feeder = None
    spy = None
    try:
        esperar_servidor(servidor)
        if jobs:
            workers = [
                lanzar(["manage.py", "db_worker"], motor, f"worker{i}.log") for i in range(2)
            ]
            feeder = threading.Thread(target=alimentar_jobs, args=(parar,), daemon=True)
            feeder.start()
        salida = RESULTADOS / f"{etiqueta}_{motor}_j{jobs}_{n}_r{rep}.carga.json"
        if pyspy:
            raw = RESULTADOS / f"{etiqueta}_{motor}_j{jobs}_{n}_r{rep}.pyspy.raw"
            spy = subprocess.Popen(
                ["py-spy", "record", "--pid", str(servidor.pid), "--duration", str(segundos)]
                + ["--rate", "100", "--format", "raw", "--threads", "--idle", "-o", str(raw)],
                stdout=_log("pyspy.log"),
                stderr=subprocess.STDOUT,
            )
        cmd = [
            sys.executable,
            str(AQUI / "load_test.py"),
            "--base",
            BASE,
            "--users",
            "30",
            "--minutes",
            str((segundos + warm) / 60),
            "--warmup",
            str(warm),
            "--out",
            str(salida),
        ]
        subprocess.run(cmd, check=True, cwd=AQUI, stdout=subprocess.DEVNULL)
        carga = json.loads(salida.read_text(encoding="utf-8"))
        if not pyspy:
            salida.unlink()
        if spy is not None:
            spy.wait(timeout=120)
    finally:
        parar.set()
        for w in workers:
            matar(w)
        matar(servidor)
    time.sleep(1)
    reg = {
        "etiqueta": etiqueta,
        "motor": motor,
        "jobs": jobs,
        "n": n,
        "rep": rep,
        "segundos_medidos": segundos,
        "carga": carga,
        "bd": estadisticas_bd(motor),
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    errs = (LOGS / "servidor.log").read_text(encoding="utf-8", errors="replace")
    reg["servidor_log_errores"] = sum(
        1 for ln in errs.splitlines() if "Error" in ln or "locked" in ln
    )
    return reg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--segundos", type=int, default=60)
    ap.add_argument("--tamanos", type=int, nargs="*", default=poblar.TAMANOS)
    ap.add_argument("--motores", nargs="*", default=["sqlite", "pg"])
    ap.add_argument("--jobs", type=int, nargs="*", default=[0, 1])
    ap.add_argument("--etiqueta", default="matriz")
    ap.add_argument("--pyspy", action="store_true")
    a = ap.parse_args()
    RESULTADOS.mkdir(exist_ok=True)
    archivo = RESULTADOS / f"{a.etiqueta}.jsonl"
    hechas = set()
    if archivo.exists():
        for ln in archivo.read_text(encoding="utf-8").splitlines():
            r = json.loads(ln)
            hechas.add((r["motor"], r["jobs"], r["n"], r["rep"]))
    meta = RESULTADOS / f"{a.etiqueta}.meta.json"
    if not meta.exists():
        meta.write_text(
            json.dumps(
                {
                    "plataforma": platform.platform(),
                    "cpu_logicos": os.cpu_count(),
                    "python": sys.version,
                    "usuarios": 30,
                    "segundos_medidos": a.segundos,
                    "warmup_s": 5,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    total = a.reps * len(a.tamanos) * len(a.jobs) * len(a.motores)
    hechas_n = 0
    for rep in range(1, a.reps + 1):
        for n in a.tamanos:
            for jobs in a.jobs:
                for motor in a.motores:
                    hechas_n += 1
                    if (motor, jobs, n, rep) in hechas:
                        continue
                    print(f"[{hechas_n}/{total}] {motor} jobs={jobs} n={n} rep={rep}", flush=True)
                    reg = una_corrida(motor, jobs, n, rep, a.segundos, a.etiqueta, a.pyspy)
                    lat = reg["carga"]["latencia_ms"]
                    print(
                        "   lista p95={:.0f} alta p95={:.0f} patch p95={:.0f} err={}".format(
                            lat["list"]["p95"] or -1,
                            lat["create"]["p95"] or -1,
                            lat["patch"]["p95"] or -1,
                            reg["carga"]["errores"],
                        ),
                        flush=True,
                    )
                    with archivo.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(reg) + "\n")
    pg.parar()


if __name__ == "__main__":
    main()
