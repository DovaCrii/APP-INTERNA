"""Respaldo y restauración del viewer, sin tablas de Diseño. SQLite real en subprocesos; datos FIXTURE."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parents[2]
RAIZ = SERVER.parent


def _entorno(carpeta: Path) -> dict:
    carpeta.mkdir(parents=True)
    (carpeta / "ajustes_viewer_respaldo.py").write_text(
        "from config.settings.viewer_test import *  # noqa\n"
        "DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3',\n"
        f"    'NAME': {str(carpeta / 'base.sqlite3')!r}}}}}\n"
        f"ALMACEN_DIR = __import__('pathlib').Path({str(carpeta / 'almacen')!r})\n",
        encoding="utf-8",
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JEJ_", "DJANGO_"))}
    env["DJANGO_SETTINGS_MODULE"] = "ajustes_viewer_respaldo"
    env["PYTHONPATH"] = os.pathsep.join([str(carpeta), str(SERVER), str(RAIZ / "worker")])
    env["PYTHONUTF8"] = "1"
    return env


def _ok(env: dict, *args: str) -> str:
    r = subprocess.run(
        [sys.executable, "manage.py", *args], cwd=SERVER, env=env, capture_output=True, text=True,
        encoding="utf-8", timeout=300,
    )  # fmt: skip
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def test_respaldar_y_restaurar(tmp_path):
    origen = _entorno(tmp_path / "origen")
    _ok(origen, "migrate", "-v", "0")
    crear = "from accounts.models import User; User.objects.create_user('fx-respaldo')"
    _ok(origen, "shell", "-c", crear)
    _ok(origen, "respaldar", str(tmp_path / "respaldos"))
    (carpeta,) = (tmp_path / "respaldos").iterdir()
    nuevo = _entorno(tmp_path / "nuevo")
    assert "restaurado" in _ok(nuevo, "restaurar", str(carpeta))
    contar = "from accounts.models import User; print(User.objects.filter(username='fx-respaldo').count())"
    assert _ok(nuevo, "shell", "-c", contar).strip().endswith("1")
