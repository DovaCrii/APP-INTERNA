"""Ida y vuelta de respaldo y restauración sobre PostgreSQL real (encargo 36). Solo datos sintéticos.

Crea dos bases temporales en el servidor de `JEJ_DB_*` (la cuenta necesita CREATEDB) y las borra al terminar. Usa los
`pg_dump` y `pg_restore` del PATH.
"""

from __future__ import annotations

import os
import uuid

import pytest
from django.db import connection

from tests.django.test_respaldo import DOC, SEMBRAR, SERVER, _manage, _ok

pytestmark = [
    pytest.mark.pg,
    pytest.mark.skipif(
        connection.vendor != "postgresql", reason="requiere PostgreSQL (JEJ_DB_ENGINE=postgresql)"
    ),
]


def _administrar(sql: str) -> None:
    import psycopg

    with psycopg.connect(
        host=os.environ["JEJ_DB_HOST"],
        port=os.environ.get("JEJ_DB_PORT") or None,
        user=os.environ["JEJ_DB_USER"],
        password=os.environ["JEJ_DB_PASSWORD"],
        dbname=os.environ["JEJ_DB_NAME"],
        sslmode=os.environ["JEJ_DB_SSLMODE_TEST"],
        autocommit=True,
    ) as c:
        c.execute(sql)


def _entorno(base: str, almacen) -> dict:
    env = dict(os.environ)
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
    env["PYTHONPATH"] = os.pathsep.join([str(SERVER), str(SERVER.parent / "worker")])
    env["PYTHONUTF8"] = "1"
    env["JEJ_DB_NAME"] = base
    env["JEJ_ALMACEN_DIR"] = str(almacen)
    return env


@pytest.fixture
def bases():
    sufijo = uuid.uuid4().hex[:8]
    nombres = (f"respaldo_origen_{sufijo}", f"respaldo_destino_{sufijo}")
    try:
        for nombre in nombres:
            _administrar(f"CREATE DATABASE {nombre}")
        yield nombres
    finally:
        for nombre in nombres:
            _administrar(f"DROP DATABASE IF EXISTS {nombre} WITH (FORCE)")


def test_ida_y_vuelta_en_postgresql(bases, tmp_path):
    origen = _entorno(bases[0], tmp_path / "origen")
    _ok(origen, "migrate", "-v", "0")
    _ok(origen, "sembrar_topo_fx")
    _ok(origen, "sembrar_seguimiento_fx")  # versiones de diseño, para `route_sha256`
    _ok(origen, "shell", "-c", SEMBRAR)
    _ok(origen, "respaldar", str(tmp_path / "respaldos"))
    (carpeta,) = (tmp_path / "respaldos").iterdir()
    assert (carpeta / "base.dump").stat().st_size > 0

    destino = _entorno(bases[1], tmp_path / "destino")
    # `restaurar` compara filas por tabla, `route_sha256` y el SHA-256 de cada documento
    assert "restaurado" in _ok(destino, "restaurar", str(carpeta))
    (doc,) = (tmp_path / "destino").rglob("*.pdf")
    assert doc.read_bytes() == DOC
    consulta = "from accounts.models import User; print(User.objects.filter(username='fx-respaldo').count())"
    assert _ok(destino, "shell", "-c", consulta).strip().endswith("1")
    # control negativo: la base ya tiene datos
    r = _manage(destino, "restaurar", str(carpeta))
    assert r.returncode != 0 and "La base no está vacía" in r.stderr
