"""SOFOS Viewer no necesita el paquete del worker (encargo 60)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parents[2]

BLOQUEO = """
import sys
sys.modules["jej_worker"] = None  # cualquier import del worker falla
import django
django.setup()
"""


def _correr(codigo: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JEJ_", "DJANGO_"))}
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.viewer_test"
    env["PYTHONPATH"] = str(SERVER)
    return subprocess.run(
        [sys.executable, "-c", BLOQUEO + codigo], cwd=SERVER, env=env, capture_output=True,
        text=True, timeout=120,
    )  # fmt: skip


def test_las_rutas_del_viewer_cargan_sin_el_worker():
    r = _correr("import config.urls_viewer\nimport visor.publicacion\n")
    assert r.returncode == 0, r.stdout + r.stderr


def test_control_negativo_el_import_antiguo_falla_sin_el_worker():
    r = _correr("from jej_worker.preparar.nube import publicar\n")
    assert r.returncode != 0 and "jej_worker" in r.stderr
