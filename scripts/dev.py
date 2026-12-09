"""Levanta en local el servidor ASGI y el worker (sin Caddy en el encargo 1). Ctrl+C termina ambos."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SERVER = RAIZ / "server"


def main() -> int:
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.local"}
    env["PYTHONPATH"] = os.pathsep.join(
        [str(SERVER), str(RAIZ / "worker"), env.get("PYTHONPATH", "")]
    )
    web = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "config.asgi:application",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ],
        cwd=SERVER,
        env=env,
    )
    worker = subprocess.Popen([sys.executable, "manage.py", "db_worker"], cwd=SERVER, env=env)
    print("web: http://127.0.0.1:8000/health/  ·  worker: db_worker  ·  Ctrl+C para terminar")
    try:
        while web.poll() is None and worker.poll() is None:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in (web, worker):
            if p.poll() is None:
                p.terminate()
        for p in (web, worker):
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
