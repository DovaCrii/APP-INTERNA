"""Respaldo y restauración (encargo 36). Solo datos sintéticos; SQLite real en subprocesos.

PostgreSQL (`pg_dump`/`pg_restore`) NO queda probado aquí: solo que la contraseña no viaja en los argumentos.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from core import respaldo

SERVER = Path(__file__).resolve().parents[2]
RAIZ = SERVER.parent
DOC = b"FIXTURE documento"


def _ajustes(carpeta: Path) -> dict:
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "ajustes_respaldo.py").write_text(
        "from config.settings.test import *  # noqa\n"
        "DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3',\n"
        f"    'NAME': {str(carpeta / 'base.sqlite3')!r}}}}}\n"
        f"ALMACEN_DIR = __import__('pathlib').Path({str(carpeta / 'almacen')!r})\n",
        encoding="utf-8",
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JEJ_", "DJANGO_"))}
    env["DJANGO_SETTINGS_MODULE"] = "ajustes_respaldo"
    env["PYTHONPATH"] = os.pathsep.join([str(carpeta), str(SERVER), str(RAIZ / "worker")])
    env["PYTHONUTF8"] = "1"  # el hijo escribe en UTF-8 aunque la consola use otra página de códigos
    return env


def _manage(env: dict, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "manage.py", *args], cwd=SERVER, env=env, capture_output=True, text=True,
        encoding="utf-8", timeout=300,
    )  # fmt: skip


def _ok(env, *args) -> str:
    r = _manage(env, *args)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


SEMBRAR = """
import hashlib
from accounts.models import User
from core.models import SourceFile
from django.conf import settings
doc = b"FIXTURE documento"
sha = hashlib.sha256(doc).hexdigest()
ruta = f"fuentes/{sha[:2]}/{sha}.pdf"
destino = settings.ALMACEN_DIR / ruta
destino.parent.mkdir(parents=True)
destino.write_bytes(doc)
u = User.objects.create_user("fx-respaldo", password=None)
SourceFile.objects.create(sha256=sha, tamano_bytes=len(doc), tipo_verificado="pdf",
    nombre_original="fx.pdf", ruta_relativa=ruta, subido_por=u)
"""


@pytest.fixture(scope="module")
def hecho(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("respaldo")
    env = _ajustes(tmp / "origen")
    _ok(env, "migrate", "-v", "0")
    _ok(env, "sembrar_topo_fx")
    _ok(env, "sembrar_seguimiento_fx")  # trae versiones de diseño, para `route_sha256`
    _ok(env, "shell", "-c", SEMBRAR)
    destino = tmp / "respaldos"
    _ok(env, "respaldar", str(destino))
    (carpeta,) = destino.iterdir()
    return env, carpeta


def test_restaura_en_base_y_carpeta_vacias(hecho, tmp_path):
    _, carpeta = hecho
    env = _ajustes(tmp_path / "nueva")
    assert "restaurado" in _ok(env, "restaurar", str(carpeta))
    (doc,) = (tmp_path / "nueva" / "almacen").rglob("*.pdf")
    assert doc.read_bytes() == DOC
    consulta = "from accounts.models import User; print(User.objects.filter(username='fx-respaldo').count())"
    assert _ok(env, "shell", "-c", consulta).strip().endswith("1")
    m = respaldo.comprobar(carpeta)
    assert m["route_sha256"] and m["filas"]["design_designversion"] == len(m["route_sha256"])


@pytest.mark.parametrize("campo", ["filas", "route_sha256"])
def test_filas_o_route_sha256_distintos_se_detectan(hecho, tmp_path, campo):
    import json
    import shutil

    _, carpeta = hecho
    copia = tmp_path / carpeta.name
    shutil.copytree(carpeta, copia)
    m = json.loads((copia / "manifiesto.json").read_text(encoding="utf-8"))
    clave = "design_designversion" if campo == "filas" else next(iter(m["route_sha256"]))
    m[campo][clave] = 999 if campo == "filas" else "0" * 64
    (copia / "manifiesto.json").write_text(json.dumps(m), encoding="utf-8")
    r = _manage(_ajustes(tmp_path / "nueva"), "restaurar", str(copia))
    assert r.returncode != 0 and "INTEGRIDAD_ROTA" in r.stderr and campo in r.stderr


def test_un_byte_alterado_no_restaura_nada(hecho, tmp_path):
    import shutil

    _, carpeta = hecho
    copia = tmp_path / carpeta.name
    shutil.copytree(carpeta, copia)
    (doc,) = copia.rglob("*.pdf")
    doc.write_bytes(DOC[:-1] + b"X")
    env = _ajustes(tmp_path / "nueva")
    r = _manage(env, "restaurar", str(copia))
    assert r.returncode != 0 and "INTEGRIDAD_ROTA" in r.stderr
    assert not (tmp_path / "nueva" / "almacen").exists()
    base = tmp_path / "nueva" / "base.sqlite3"
    assert not base.exists() or base.stat().st_size == 0


def test_se_niega_sobre_una_base_con_datos(hecho):
    env, carpeta = hecho
    r = _manage(env, "restaurar", str(carpeta))
    assert r.returncode != 0 and "La base no está vacía" in r.stderr


def test_se_niega_si_el_almacen_tiene_algo(hecho, tmp_path):
    _, carpeta = hecho
    env = _ajustes(tmp_path / "nueva")
    (tmp_path / "nueva" / "almacen").mkdir()
    (tmp_path / "nueva" / "almacen" / "previo").write_bytes(b"x")
    r = _manage(env, "restaurar", str(carpeta))
    assert r.returncode != 0 and "almacén no está vacía" in r.stderr


def test_una_ruta_fuera_del_respaldo_se_rechaza(hecho, tmp_path):
    import json
    import shutil

    _, carpeta = hecho
    copia = tmp_path / carpeta.name
    shutil.copytree(carpeta, copia)
    m = json.loads((copia / "manifiesto.json").read_text(encoding="utf-8"))
    m["archivos"]["almacen/../../fuera"] = "0" * 64
    (copia / "manifiesto.json").write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(respaldo.IntegridadRota, match="ruta no admitida"):
        respaldo.comprobar(copia)


def test_depurar_solo_borra_respaldos_completos_y_antiguos(tmp_path):
    nombres = [f"respaldo-2026010{i}T000000000000Z" for i in range(1, 5)]
    for n in nombres:
        (tmp_path / n).mkdir()
        (tmp_path / n / "manifiesto.json").write_text("{}")
    (tmp_path / "respaldo-20250101T000000000000Z").mkdir()  # sin manifiesto
    (tmp_path / "otra-cosa").mkdir()
    respaldo.depurar(tmp_path, 2)
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(
        [*nombres[2:], "respaldo-20250101T000000000000Z", "otra-cosa"]
    )
    with pytest.raises(respaldo.ErrorRespaldo):
        respaldo.depurar(tmp_path, 0)


def test_pg_no_pone_la_contrasena_en_los_argumentos(monkeypatch, settings):
    visto = {}

    def falso(args, env, **kwargs):
        visto.update(args=args, env=env)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(respaldo.subprocess, "run", falso)
    settings.DATABASES = {
        "default": {
            "HOST": "db.fixture.invalid", "PORT": "", "USER": "fx", "PASSWORD": "FIXTURE-clave",
            "NAME": "fx", "OPTIONS": {"sslmode": "require"},
        }
    }  # fmt: skip
    respaldo._pg("pg_dump", "fx")
    assert visto["args"] == ["pg_dump", "fx"]
    assert visto["env"]["PGPASSWORD"] == "FIXTURE-clave" and "PGPORT" not in visto["env"]


_DORMIR = ("-c", "import time; time.sleep(60)")


def _base_pg_fx(settings) -> None:
    settings.DATABASES = {
        "default": {
            "HOST": "db.fixture.invalid", "PORT": "", "USER": "fx", "PASSWORD": "FIXTURE-clave",
            "NAME": "fx", "OPTIONS": {"sslmode": "require"},
        }
    }  # fmt: skip


def test_al_vencer_el_plazo_no_queda_respaldo_parcial(monkeypatch, settings, tmp_path):
    _base_pg_fx(settings)
    settings.RESPALDO_PLAZO_S = 1  # FIXTURE

    def volcar(destino):
        destino.write_bytes(b"a medias")
        respaldo._pg(sys.executable, *_DORMIR)

    monkeypatch.setattr(respaldo, "_volcar_base", volcar)
    with pytest.raises(respaldo.ErrorRespaldo, match="superó el plazo de 1 s"):
        respaldo.respaldar(tmp_path / "destino")
    assert list((tmp_path / "destino").iterdir()) == []


def test_sin_plazo_se_avisa(settings, caplog):
    _base_pg_fx(settings)
    settings.RESPALDO_PLAZO_S = None
    respaldo._pg(sys.executable, "-c", "")
    assert "sin plazo declarado" in caplog.text


@pytest.mark.parametrize(
    "valor,bien", [("", True), ("600", True), ("0", False), ("-1", False), ("x", False)]
)
def test_el_plazo_declarado_es_un_entero_positivo(tmp_path, valor, bien):
    env = {**_ajustes(tmp_path), "JEJ_RESPALDO_PLAZO_S": valor}
    r = _manage(env, "check")
    assert (r.returncode == 0) is bien, r.stdout + r.stderr
    assert bien or "JEJ_RESPALDO_PLAZO_S" in r.stderr
