"""La plataforma no tiene registro libre, aunque la variable del viewer esté puesta (encargo 62)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parents[2]


def test_la_variable_del_viewer_no_enciende_la_plataforma():
    env = {
        **os.environ,
        "JEJ_REGISTRO_LIBRE": "1",
        "JEJ_REGISTRO_DOMINIO": "oficina.invalid",
        "DJANGO_SETTINGS_MODULE": "config.settings.test",
        "PYTHONPATH": os.pathsep.join([str(SERVER), str(SERVER.parent / "worker")]),
    }
    r = subprocess.run(
        [sys.executable, "-c", "from django.conf import settings as s; print(s.REGISTRO_LIBRE, repr(s.REGISTRO_DOMINIO))"],
        cwd=SERVER, env=env, capture_output=True, text=True, timeout=120,
    )  # fmt: skip
    assert r.returncode == 0 and r.stdout.split() == ["False", "''"], (r.stdout, r.stderr)


def test_la_plataforma_no_tiene_la_ruta(client, db):
    assert client.get("/crear-cuenta/").status_code == 404
    assert client.post("/crear-cuenta/", {"usuario": "fx"}).status_code == 404
