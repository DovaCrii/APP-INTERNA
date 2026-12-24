"""Servidor FIXTURE para el E2E de gestión (ADR 0035, T7): base nueva, migrar, sembrar y servir.

Usa `config.settings.e2e` (DEBUG, SQLite propia, inicio de sesión de prueba de los usuarios `fx-*`).
Nunca apunta a la base de desarrollo ni a una compartida. Puerto fijo 8791.
"""

from __future__ import annotations

import os
import secrets
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SERVER = RAIZ / "server"
PUERTO = "8791"


def main() -> int:
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.e2e", "JEJ_E2E_LOGIN": "1"}
    env["PYTHONPATH"] = os.pathsep.join(
        [str(SERVER), str(RAIZ / "worker"), env.get("PYTHONPATH", "")]
    )
    # clave de las cuentas FIXTURE con ingreso real: la entrega Playwright o se genera al azar; no se muestra
    env.setdefault("JEJ_FX_CLAVE", secrets.token_urlsafe(18))
    # clave de la referencia del Mandante (encargo 33): al azar en cada corrida; no se muestra
    env.setdefault("JEJ_CLAVE_SEUDONIMO", secrets.token_urlsafe(32))
    for sufijo in ("", "-wal", "-shm"):
        Path(SERVER / ".local" / f"e2e.sqlite3{sufijo}").unlink(missing_ok=True)
    (SERVER / ".local").mkdir(exist_ok=True)
    for comando in (
        ["migrate", "-v", "0"],
        ["sembrar_topo_fx"],
        ["sembrar_acceso_fx"],
        ["sembrar_seguimiento_fx"],
    ):
        r = subprocess.run([sys.executable, "manage.py", *comando], cwd=SERVER, env=env)
        if r.returncode:
            return r.returncode
    return subprocess.call(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{PUERTO}", "--noreload"],
        cwd=SERVER,
        env=env,
    )


if __name__ == "__main__":
    sys.exit(main())
